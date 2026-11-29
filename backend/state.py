import logging
import math
import os
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from logging.handlers import RotatingFileHandler
from typing import Any, Dict, List, Optional

from fastapi import HTTPException

from backend.db import GarudaSenseDB
from backend.edge_pipeline import RealVideoCVPipeline
from backend.forensic_vault import BSA2023EvidenceVault

try:
    from backend.pdf_generator import generate_bsa63_pdf, generate_mission_aar_pdf
    HAS_REPORTLAB = True
except ImportError:
    generate_bsa63_pdf = None
    generate_mission_aar_pdf = None
    HAS_REPORTLAB = False

MEDIA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "media")
UPLOADS_DIR = os.path.join(MEDIA_DIR, "uploads")
EVIDENCE_PDF_DIR = os.environ.get("GARUDASENSE_EVIDENCE_DIR") or os.path.join(os.path.dirname(__file__), "evidence_storage")
LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(EVIDENCE_PDF_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)


def _configure_audit_logger() -> logging.Logger:
    logger = logging.getLogger("garudasense.audit")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = RotatingFileHandler(
            os.path.join(LOGS_DIR, "garudasense.log"),
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
        logger.addHandler(handler)
    return logger


audit_logger = _configure_audit_logger()
PROCESS_START_MONOTONIC = time.monotonic()

vault = BSA2023EvidenceVault(
    device_serial_mac="Local video replay",
    storage_dir=EVIDENCE_PDF_DIR,
)

USERS_DB = {
    "operator": {
        "username": "operator",
        "password": "operator123",
        "role": "operator",
        "full_name": "Operator R. Kumar",
        "designation": "Drone Pilot / Sub-Inspector",
        "station": "TGICCC Sector-4 Tactical Unit",
    },
    "supervisor": {
        "username": "supervisor",
        "password": "supervisor123",
        "role": "supervisor",
        "full_name": "ACP V. Sharma, IPS",
        "designation": "Assistant Commissioner of Police",
        "station": "Hyderabad Central Zone Command",
    },
    "forensic_auditor": {
        "username": "forensic_auditor",
        "password": "auditor123",
        "role": "forensic_auditor",
        "full_name": "Dr. K. Srinivas",
        "designation": "Chief Cyber Forensic Examiner (Sec 39(2))",
        "station": "Telangana State Forensic Science Laboratory",
    },
}

db = GarudaSenseDB()

_created_now = datetime.now(timezone.utc)
_default_mission = {
    "mission_id": "M-HYD-2026-01",
    "zone_name": "Local video replay",
    "created_at": _created_now.isoformat(),
    "retention_ttl_hours": 24.0,
    "expires_at_utc": (_created_now + timedelta(hours=24)).isoformat(),
    "status": "REPLAY",
}
missions: Dict[str, Dict[str, Any]] = db.load_missions()
if "M-HYD-2026-01" not in missions:
    missions["M-HYD-2026-01"] = _default_mission
    db.save_mission(_default_mission)

watchlists: Dict[str, Dict[str, Dict[str, Any]]] = {}
hitl_alerts: Dict[str, List[Dict[str, Any]]] = db.load_hitl_alerts()
_dedup_monotonic: Dict[tuple, float] = {}
frame_lock = threading.RLock()

default_video = os.path.join(MEDIA_DIR, "surveillance_sample_1.mp4")
if not os.path.exists(default_video) and os.path.exists(MEDIA_DIR):
    mp4s = [os.path.join(MEDIA_DIR, f) for f in os.listdir(MEDIA_DIR) if f.endswith(".mp4")]
    if mp4s:
        default_video = mp4s[0]

weights_path = os.path.join(os.path.dirname(MEDIA_DIR), "..", "yolov8n.pt")
cv_pipeline = RealVideoCVPipeline(default_video, weights_path=weights_path)

TELEMETRY_TRACK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_hyderabad_telemetry.json")
flight_telemetry_track: List[Dict[str, Any]] = []
if os.path.exists(TELEMETRY_TRACK_PATH):
    try:
        import json
        with open(TELEMETRY_TRACK_PATH, "r", encoding="utf-8") as f:
            flight_telemetry_track = json.load(f)
    except Exception as _e:
        audit_logger.warning("Could not load flight telemetry track: %s", _e)

stream_state: Dict[str, Any] = {
    "is_running": True,
    "total_frames": 0,
    "low_bw_mode": False,
    "privacy_blur": True,
    "show_flow_overlay": True,
    "geofence_enabled": False,
    "vision_mode": "rgb",
    "drone_override": None,
    "telemetry_track": flight_telemetry_track,
    "active_dispatch_route": None,
    "last_valid_telemetry": None,
    "last_valid_geospatial": None,
    "telemetry_status": "NOMINAL",
    "gps_spoof_warning": None,
    "active_ws_clients": 0,
    "last_fps": 0.0,
    "last_error_utc": None,
    "active_video": os.path.basename(default_video) if default_video else "surveillance_sample_1.mp4",
    "target_fps": 12.0,
}

RESPONDER_UNITS: List[Dict[str, Any]] = [
    {"unit_id": "FRV-HYD-112-04", "unit_type": "FRV", "lat": 17.4215, "lon": 78.4775, "speed_kmh": 35.0},
    {"unit_id": "2W-BLUECOLT-19", "unit_type": "Two-Wheeler", "lat": 17.4258, "lon": 78.4702, "speed_kmh": 45.0},
    {"unit_id": "2W-BLUECOLT-27", "unit_type": "Two-Wheeler", "lat": 17.4162, "lon": 78.4648, "speed_kmh": 45.0},
]


def get_vault() -> BSA2023EvidenceVault:
    app_mod = sys.modules.get("backend.app")
    return getattr(app_mod, "vault", vault) if app_mod is not None else vault


def get_db() -> GarudaSenseDB:
    app_mod = sys.modules.get("backend.app")
    return getattr(app_mod, "db", db) if app_mod is not None else db


def get_hitl_alerts() -> Dict[str, List[Dict[str, Any]]]:
    app_mod = sys.modules.get("backend.app")
    return getattr(app_mod, "hitl_alerts", hitl_alerts) if app_mod is not None else hitl_alerts


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def assign_nearest_unit(lat: float, lon: float) -> Dict[str, Any]:
    best = None
    for unit in RESPONDER_UNITS:
        dist_m = _haversine_m(lat, lon, unit["lat"], unit["lon"])
        speed_mps = unit["speed_kmh"] * 1000.0 / 3600.0
        eta_sec = round(dist_m / speed_mps, 1)
        cand = {
            "assigned_unit": unit["unit_id"],
            "unit_type": unit["unit_type"],
            "unit_lat": unit["lat"],
            "unit_lon": unit["lon"],
            "distance_m": round(dist_m, 1),
            "eta_sec": eta_sec,
            "route_feature": {
                "type": "Feature",
                "properties": {"unit_id": unit["unit_id"], "distance_m": round(dist_m, 1), "eta_sec": eta_sec},
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[unit["lon"], unit["lat"]], [lon, lat]],
                },
            },
        }
        if best is None or cand["distance_m"] < best["distance_m"]:
            best = cand
    return best


def activate_source(path: str, display_name: str) -> None:
    with frame_lock:
        try:
            cv_pipeline.open_video(path)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        stream_state["active_video"] = display_name
        stream_state["total_frames"] = 0
        stream_state.pop("last_payload", None)


def record_deduplicated_alert(
    mission_id: str,
    alert_type: str,
    dedup_key: str,
    new_alert: Dict[str, Any],
    window_seconds: float = 10.0,
) -> Dict[str, Any]:
    """Deduplicate open alerts with the same (type, key) within a monotonic 10-second sliding window."""
    alerts_store = get_hitl_alerts()
    mission_alerts = alerts_store.setdefault(mission_id, [])
    now_mono = time.monotonic()
    now_iso = datetime.now(timezone.utc).isoformat()
    dedup_slot = (mission_id, alert_type, dedup_key)
    for existing in mission_alerts:
        if (
            existing.get("status") == "PENDING_CONFIRMATION"
            and existing.get("type") == alert_type
            and existing.get("dedup_key") == dedup_key
        ):
            prev_mono = _dedup_monotonic.get(dedup_slot)
            within_window = prev_mono is not None and 0.0 <= (now_mono - prev_mono) <= window_seconds
            if prev_mono is None:
                # Restart fallback when in-memory monotonic state was cleared
                last_seen_raw = existing.get("last_seen_utc") or existing.get("timestamp_utc")
                try:
                    last_seen = datetime.fromisoformat(last_seen_raw)
                    within_window = 0.0 <= (datetime.now(timezone.utc) - last_seen).total_seconds() <= window_seconds
                except (TypeError, ValueError):
                    within_window = False
            if within_window:
                existing["occurrence_count"] = int(existing.get("occurrence_count", 1)) + 1
                existing["last_seen_utc"] = now_iso
                _dedup_monotonic[dedup_slot] = now_mono
                existing["confidence"] = max(
                    float(existing.get("confidence", 0.0)),
                    float(new_alert.get("confidence", 0.0)),
                )
                if "density_ppm2" in new_alert and new_alert["density_ppm2"] is not None:
                    existing["density_ppm2"] = max(
                        float(existing.get("density_ppm2", 0.0)),
                        float(new_alert["density_ppm2"]),
                    )
                db.save_alert(mission_id, existing)
                return existing

    new_alert["dedup_key"] = dedup_key
    new_alert["occurrence_count"] = int(new_alert.get("occurrence_count", 1))
    new_alert["last_seen_utc"] = now_iso
    new_alert.setdefault("timestamp_utc", now_iso)
    _dedup_monotonic[dedup_slot] = now_mono
    mission_alerts.insert(0, new_alert)
    db.save_alert(mission_id, new_alert)
    return new_alert


def purge_unsealed_mission_data(mission_id: str) -> Dict[str, Any]:
    """DPDP data-minimization purge: wipe unsealed ring-buffer frames and unconfirmed alerts."""
    active_vault = get_vault()
    alerts_store = get_hitl_alerts()
    with frame_lock:
        with active_vault.buffer_lock:
            purged_frames = len(active_vault.ring_buffer)
            active_vault.ring_buffer.clear()
        mission_alerts = alerts_store.get(mission_id, [])
        kept = [a for a in mission_alerts if a.get("status") != "PENDING_CONFIRMATION"]
        purged_alerts = len(mission_alerts) - len(kept)
        alerts_store[mission_id] = kept
        for key in [k for k in _dedup_monotonic if k[0] == mission_id]:
            _dedup_monotonic.pop(key, None)
        db.sync_mission_alerts(mission_id, kept)
        cv_pipeline._trails.clear()
        cv_pipeline._last_crops.clear()
        cv_pipeline._zone_entry_time.clear()
        stream_state.pop("last_payload", None)

    preserved_sealed = len(active_vault.get_all_sealed_evidence())
    return {
        "status": "purged",
        "mission_id": mission_id,
        "purged_ring_buffer_frames": purged_frames,
        "purged_unconfirmed_alerts": purged_alerts,
        "preserved_sealed_records": preserved_sealed,
        "purged_at_utc": datetime.now(timezone.utc).isoformat(),
    }
