import asyncio
import base64
import hashlib
import json
import logging
import math
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, List, Optional, Tuple

import cv2
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders

from backend.homography_gis import project_fov_and_targets, validate_telemetry_kinematics
from backend.routers import auth, forensics, media, missions as missions_router
from backend.schemas import ErrorResponse, HealthzResponse, SystemMetricsResponse, TelemetryPacket
from backend.state import (
    PROCESS_START_MONOTONIC,
    audit_logger,
    cv_pipeline,
    db,
    frame_lock,
    get_vault,
    hitl_alerts,
    missions,
    purge_unsealed_mission_data,
    record_deduplicated_alert,
    stream_state,
    vault,
    watchlists,
)

OPENAPI_TAGS = [
    {"name": "system", "description": "Gateway health & readiness probes."},
    {"name": "auth", "description": "JWT authentication & TGICCC RBAC operator profiles."},
    {"name": "missions", "description": "HITL alerts, CAP v1.2 Dial-112 dispatch, watchlist Re-ID, cross-drone handover, AAR PDF, & DPDP purge."},
    {"name": "forensics", "description": "BSA-2023 Section 63(4) evidence sealing, PDF/clip export, & SHA-256 tamper verification."},
    {"name": "media", "description": "Video source management, vision modes, optical-flow overlay, geofence, & demo controls."},
    {"name": "telemetry", "description": "UAV kinematic telemetry ingestion, GPS spoofing guard, & live stream state."},
]

@asynccontextmanager
async def lifespan(_fastapi_app: FastAPI):
    """Ensure clean CV capture startup and daemon reader shutdown on Ctrl+C / SIGTERM."""
    stream_state["is_running"] = True
    with frame_lock:
        if (cv_pipeline.cap is None or not cv_pipeline.cap.isOpened()) and cv_pipeline.video_source:
            try:
                cv_pipeline.open_video(cv_pipeline.video_source)
            except (ValueError, TimeoutError) as exc:
                logging.getLogger(__name__).warning("Deferred video open on startup: %s", exc)
    try:
        yield
    finally:
        stream_state["is_running"] = False
        cv_pipeline.stop(shutdown_workers=True)
        audit_logger.info("GATEWAY_SHUTDOWN")


app = FastAPI(
    title="GarudaSense Tactical Command Gateway — CipherCop 2026",
    description="Edge-Native Aerial Vision, Crowd Fluid Dynamics, NEXTGEN TGERSS CAP v1.2 & BSA-2023 Digital Evidence Vault",
    version="2.4.0",
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": f"HTTP_{exc.status_code}",
            "detail": exc.detail,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        },
    )


def _sanitize_validation_detail(value: Any) -> Any:
    """Convert non-JSON values (NaN/Inf floats, bytes, exceptions) in validation errors into JSON-safe values."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, BaseException):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _sanitize_validation_detail(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_sanitize_validation_detail(item) for item in value]
    return str(value)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "VALIDATION_ERROR",
            "detail": _sanitize_validation_detail(exc.errors()),
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    stream_state["last_error_utc"] = datetime.now(timezone.utc).isoformat()
    audit_logger.exception("UNHANDLED_ERROR path=%s", request.url.path)
    logging.getLogger(__name__).exception("Unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "error": "INTERNAL_SERVER_ERROR",
            "detail": "An unexpected internal error occurred.",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        },
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:5173",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SecurityHeadersMiddleware:
    """Attach security headers and route-scoped Cache-Control policy on HTTP responses."""

    def __init__(self, asgi_app):
        self.app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Referrer-Policy", "no-referrer")
                if path.startswith("/api/") or path == "/healthz":
                    headers["Cache-Control"] = "no-store"
                elif path.startswith("/assets/"):
                    headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
                elif path == "/" or path.endswith(".html"):
                    headers.setdefault("Cache-Control", "no-cache")
            await send(message)

        await self.app(scope, receive, send_with_headers)


app.add_middleware(SecurityHeadersMiddleware)

app.include_router(auth.router)
app.include_router(missions_router.router)
app.include_router(forensics.router)
app.include_router(media.router)


def _dir_size_bytes(path: str) -> int:
    total = 0
    if os.path.isdir(path):
        for root_dir, _, files in os.walk(path):
            for fname in files:
                try:
                    total += os.path.getsize(os.path.join(root_dir, fname))
                except OSError:
                    pass
    return total


@app.get("/healthz", tags=["system"], response_model=HealthzResponse, summary="Gateway health & detector backend check")
def healthz():
    db_health = db.get_health_details()
    return {
        "status": "ok" if db_health["db_status"] == "ok" else "degraded",
        "service": "GarudaSense Command Gateway",
        "compliance": "Bharatiya Sakshya Adhiniyam, 2023 (Section 63(4))",
        "cv_detector_backend": cv_pipeline.detector_backend,
        "active_video": stream_state["active_video"],
        "uptime_seconds": round(time.monotonic() - PROCESS_START_MONOTONIC, 2),
        "active_ws_clients": int(stream_state.get("active_ws_clients", 0)),
        "sqlite_status": db_health["sqlite_status"],
        "db_status": db_health["db_status"],
        "db_row_counts": db_health["row_counts"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/system/metrics", tags=["system"], response_model=SystemMetricsResponse, summary="Operational observability & resource telemetry")
def system_metrics():
    active_vault = get_vault()
    buf_count = len(active_vault.ring_buffer)
    buf_cap = active_vault.max_frames or 450
    db_health = db.get_health_details()
    return {
        "status": "ok" if db_health["db_status"] == "ok" else "degraded",
        "uptime_seconds": round(time.monotonic() - PROCESS_START_MONOTONIC, 2),
        "active_ws_clients": int(stream_state.get("active_ws_clients", 0)),
        "pipeline_fps": round(float(stream_state.get("last_fps", 0.0)), 2),
        "ram_buffer_frames": buf_count,
        "ram_buffer_capacity": buf_cap,
        "ram_buffer_utilization_pct": round((buf_count / max(1, buf_cap)) * 100.0, 1),
        "evidence_storage_bytes": _dir_size_bytes(active_vault.storage_dir),
        "sqlite_status": db_health["sqlite_status"],
        "db_status": db_health["db_status"],
        "db_row_counts": db_health["row_counts"],
        "last_error_utc": stream_state.get("last_error_utc"),
        "cv_detector_backend": cv_pipeline.detector_backend,
        "active_video": stream_state["active_video"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def next_payload(mission_id: str):
    # A playback interval is shared by concurrent viewers of the same source.
    with frame_lock:
        # DPDP auto-purge TTL check on mission tick
        mission = missions.get(mission_id)
        if mission and mission.get("expires_at_utc"):
            try:
                if datetime.now(timezone.utc) >= datetime.fromisoformat(mission["expires_at_utc"]):
                    purge_unsealed_mission_data(mission_id)
                    ttl_h = float(mission.get("retention_ttl_hours", 24.0))
                    mission["expires_at_utc"] = (datetime.now(timezone.utc) + timedelta(hours=ttl_h)).isoformat()
            except ValueError:
                pass

        start = time.monotonic()
        previous = stream_state.get("last_payload")
        if previous and start - stream_state["frame_started"] < 1 / stream_state["target_fps"]:
            return previous
        seq = stream_state["total_frames"] + 1
        drone_override = stream_state.get("drone_override")
        active_drone = drone_override or stream_state.get("last_valid_telemetry")
        telem_payload = {"frame_seq": seq}
        if active_drone and "pitch_deg" in active_drone:
            telem_payload["pitch_deg"] = active_drone["pitch_deg"]
        if active_drone and "alt_m" in active_drone:
            telem_payload["alt_m"] = active_drone["alt_m"]

        annotated, tracked_records, crowd, gate = cv_pipeline.process_next_frame(
            telemetry=telem_payload,
            watchlist=watchlists.get(mission_id, {}),
            privacy_blur=stream_state.get("privacy_blur", True),
            show_flow_overlay=stream_state.get("show_flow_overlay", True),
            geofence_enabled=stream_state.get("geofence_enabled", False),
            vision_mode=stream_state.get("vision_mode", "rgb"),
        )
        if stream_state.get("geofence_enabled", False):
            for rec in tracked_records:
                if rec.get("geofence_breach"):
                    tid = rec["track_id"]
                    record_deduplicated_alert(
                        mission_id,
                        "GEOFENCE_INTRUSION",
                        tid,
                        {
                            "alert_id": f"ALRT-GF-{seq}-{tid}",
                            "mission_id": mission_id,
                            "target_id": tid,
                            "type": "GEOFENCE_INTRUSION",
                            "title": f"Restricted Zone Intrusion ({tid}, {rec.get('dwell_seconds', 0):.1f}s dwell)",
                            "modality": "Geofence Perimeter (Point-in-Polygon)",
                            "confidence": rec.get("conf", 0.0),
                            "status": "PENDING_CONFIRMATION",
                            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                            "location": f"VIP / Barricade Zone · Frame #{seq}",
                        },
                    )
        ok, jpeg = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 70])
        if not ok:
            raise RuntimeError("Could not encode the processed frame")
        data = jpeg.tobytes()
        source = stream_state["active_video"]
        get_vault().ingest_frame_bytes(seq, data, {"source_video": source})
        low_bw = stream_state["low_bw_mode"]
        fov_polygon = None
        map_targets = []
        if active_drone is not None and "lat" in active_drone and "lon" in active_drone:
            if stream_state.get("last_valid_geospatial") and drone_override is None:
                geo = stream_state["last_valid_geospatial"]
            else:
                geo = project_fov_and_targets(
                    drone_lat=active_drone["lat"],
                    drone_lon=active_drone["lon"],
                    alt_m=active_drone.get("alt_m", 50.0),
                    pitch_deg=active_drone.get("pitch_deg", -36.0),
                    yaw_deg=active_drone.get("yaw_deg", 135.0),
                    normalized_targets=[],
                )
            fov_polygon = geo.get("fov_polygon")
            map_targets = geo.get("targets", [])
        payload = {
            "mission_id": mission_id,
            "frame_seq": seq,
            "source_video": source,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "telemetry_source": "handover" if drone_override else ("sensor" if active_drone else "unavailable"),
            "telemetry_status": stream_state.get("telemetry_status", "NOMINAL"),
            "gps_spoof_warning": stream_state.get("gps_spoof_warning"),
            "drone": active_drone,
            "fov_polygon": fov_polygon,
            "targets": map_targets,
            "tracked_persons": tracked_records,
            "crowd": crowd,
            "quality_gate": gate.to_dict(),
            "low_bw_mode": low_bw,
            "show_flow_overlay": stream_state.get("show_flow_overlay", True),
            "geofence_enabled": stream_state.get("geofence_enabled", False),
            "dispatch_route": stream_state.get("active_dispatch_route"),
            "frame_base64": None if low_bw else "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii"),
            "vault_status": {"ring_buffer_count": len(get_vault().ring_buffer), "device_serial": get_vault().device_serial_mac},
        }
        elapsed = max(1e-4, time.monotonic() - start)
        stream_state.update(
            total_frames=seq,
            frame_started=start,
            last_fps=round(1.0 / elapsed, 2),
            last_payload=payload,
        )
        return payload


@app.get("/api/v1/telemetry/latest", tags=["telemetry"], responses={503: {"model": ErrorResponse}}, summary="Fetch latest processed telemetry & frame packet")
def get_latest_telemetry():
    try:
        return next_payload("M-HYD-2026-01")
    except (ValueError, RuntimeError, cv2.error) as exc:
        raise HTTPException(503, str(exc)) from exc


@app.websocket("/ws/v1/missions/{mission_id}/live")
async def websocket_live_stream(websocket: WebSocket, mission_id: str):
    await websocket.accept()
    if mission_id not in missions:
        await websocket.close(code=1008)
        return
    stream_state["active_ws_clients"] = int(stream_state.get("active_ws_clients", 0)) + 1
    try:
        while True:
            start = time.monotonic()
            try:
                payload = await asyncio.to_thread(next_payload, mission_id)
                await websocket.send_json(payload)
            except (ValueError, RuntimeError, cv2.error) as exc:
                stream_state["last_error_utc"] = datetime.now(timezone.utc).isoformat()
                logging.getLogger(__name__).warning("Recoverable stream frame error: %s", exc)
                await asyncio.sleep(0.1)
                continue
            await asyncio.sleep(max(0, 1 / stream_state["target_fps"] - (time.monotonic() - start)))
    except WebSocketDisconnect:
        return
    except Exception as exc:
        stream_state["last_error_utc"] = datetime.now(timezone.utc).isoformat()
        logging.getLogger(__name__).warning("WebSocket stream closed cleanly: %s", exc)
        return
    finally:
        stream_state["active_ws_clients"] = max(0, int(stream_state.get("active_ws_clients", 1)) - 1)


@app.post("/api/v1/telemetry", tags=["telemetry"], summary="Ingest UAV telemetry with kinematic GPS spoofing guard")
def ingest_telemetry_packet(packet: TelemetryPacket):
    """Project a caller-supplied packet with kinematic GPS spoofing/anomaly guard."""
    prev_telem = stream_state.get("last_valid_telemetry")
    if packet.timestamp is not None:
        ts = float(packet.timestamp)
        ts_is_monotonic = False
    else:
        ts = time.monotonic()
        ts_is_monotonic = True
    prev_for_guard = prev_telem if (prev_telem and prev_telem.get("ts_is_monotonic") == ts_is_monotonic) else None
    check = validate_telemetry_kinematics(
        lat=packet.lat,
        lon=packet.lon,
        alt_m=packet.alt_m,
        pitch_deg=packet.pitch_deg,
        timestamp=ts,
        prev_telemetry=prev_for_guard,
    )
    if not check["valid"]:
        stream_state["telemetry_status"] = "GPS_ANOMALY_HOLD"
        warning = {
            "status": "GPS_ANOMALY_HOLD",
            "warning": "GPS_SPOOF_WARNING",
            "implied_speed_mps": check["implied_speed_mps"],
            "reason": check["reason"],
        }
        stream_state["gps_spoof_warning"] = warning
        stream_state.pop("last_payload", None)
        return {
            **warning,
            "geospatial": stream_state.get("last_valid_geospatial"),
        }

    geo = project_fov_and_targets(
        drone_lat=packet.lat,
        drone_lon=packet.lon,
        alt_m=packet.alt_m,
        pitch_deg=packet.pitch_deg,
        yaw_deg=packet.yaw_deg,
        normalized_targets=packet.targets,
    )
    stream_state["last_valid_telemetry"] = {
        "lat": packet.lat,
        "lon": packet.lon,
        "alt_m": packet.alt_m,
        "pitch_deg": packet.pitch_deg,
        "yaw_deg": packet.yaw_deg,
        "timestamp": ts,
        "ts_is_monotonic": ts_is_monotonic,
    }
    stream_state["last_valid_geospatial"] = geo
    stream_state["telemetry_status"] = "NOMINAL"
    stream_state["gps_spoof_warning"] = None
    stream_state.pop("last_payload", None)
    raw_summary = json.dumps(packet.model_dump()).encode("utf-8")
    digest = hashlib.sha256(raw_summary).hexdigest()
    return {
        "status": "ingested",
        "telemetry_status": "NOMINAL",
        "frame_sha256": digest,
        "geospatial": geo,
    }


@app.post("/api/v1/telemetry/step", tags=["telemetry"], summary="Advance telemetry stream by one frame")
def step_telemetry():
    """Advances telemetry stream by one frame and returns the processed frame payload."""
    return get_latest_telemetry()


FRONTEND_DIST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist")
if os.path.exists(FRONTEND_DIST):
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
