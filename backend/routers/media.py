import os
import shutil
import uuid
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from backend.schemas import ErrorResponse, ResetDemoResponse
from backend.security import save_validated_video_upload
from backend.state import (
    MEDIA_DIR,
    UPLOADS_DIR,
    activate_source,
    audit_logger,
    cv_pipeline,
    db,
    frame_lock,
    get_hitl_alerts,
    get_vault,
    stream_state,
    watchlists,
)

router = APIRouter(tags=["media"])


@router.get("/api/v1/media/sources")
def list_media_sources():
    sources = []
    if os.path.exists(MEDIA_DIR):
        for f in os.listdir(MEDIA_DIR):
            if f.lower().endswith((".mp4", ".avi", ".mov", ".mkv")):
                fp = os.path.join(MEDIA_DIR, f)
                sources.append({
                    "filename": f,
                    "size_mb": round(os.path.getsize(fp) / (1024 * 1024), 2),
                    "is_active": stream_state["active_video"] == f,
                    "type": "preloaded",
                })
    if os.path.exists(UPLOADS_DIR):
        for f in os.listdir(UPLOADS_DIR):
            if f.lower().endswith((".mp4", ".avi", ".mov", ".mkv")):
                fp = os.path.join(UPLOADS_DIR, f)
                sources.append({
                    "filename": f,
                    "size_mb": round(os.path.getsize(fp) / (1024 * 1024), 2),
                    "is_active": stream_state["active_video"] == f,
                    "type": "uploaded",
                })
    return sources


@router.post("/api/v1/media/select")
def select_media_source(filename: str = Form(...)):
    safe_name = os.path.basename(filename)
    if filename.isdigit() or filename.startswith("rtsp://") or filename.startswith("http://"):
        activate_source(filename, filename)
        return {"status": "selected", "active_video": filename}

    for folder in [MEDIA_DIR, UPLOADS_DIR]:
        candidate = os.path.join(folder, safe_name)
        if os.path.exists(candidate):
            activate_source(candidate, safe_name)
            return {"status": "selected", "active_video": safe_name}

    raise HTTPException(status_code=404, detail=f"Video file '{filename}' not found.")


@router.post(
    "/api/v1/media/live_source",
    responses={400: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
    summary="Switch to a live laptop webcam (webcam:0) or RTSP stream with 3s timeout & automatic fallback",
)
def select_live_source(source: str = Form("webcam:0")):
    raw = source.strip()
    if raw.startswith("webcam:"):
        idx_str = raw.split(":", 1)[1].strip()
        if not idx_str.isdigit():
            raise HTTPException(status_code=400, detail="Invalid webcam index. Expected format 'webcam:0'.")
        capture_target: object = int(idx_str)
    elif raw.lower().startswith(("rtsp://", "rtsps://")):
        capture_target = raw
    else:
        raise HTTPException(status_code=400, detail="Live source must be 'webcam:<index>' or an 'rtsp://' URL.")

    prev_video = stream_state.get("active_video", "surveillance_sample_1.mp4")
    with frame_lock:
        try:
            cv_pipeline.open_video(capture_target, timeout_sec=3.0)
            stream_state["active_video"] = raw
            stream_state["total_frames"] = 0
            stream_state.pop("last_payload", None)
            audit_logger.info("LIVE_SOURCE_ACTIVE source=%s", raw)
            return {
                "status": "live_active",
                "active_video": raw,
                "fps": round(float(cv_pipeline.fps or 30.0), 2),
            }
        except Exception as exc:
            audit_logger.warning("LIVE_SOURCE_FAILED source=%s err=%s reverted_to=%s", raw, exc, prev_video)
            # Ensure previous bundled clip remains open and healthy
            if cv_pipeline.cap is None or not cv_pipeline.cap.isOpened():
                fallback_path = os.path.join(MEDIA_DIR, os.path.basename(str(prev_video)))
                if os.path.isfile(fallback_path):
                    try:
                        cv_pipeline.open_video(fallback_path)
                    except Exception:
                        pass
            raise HTTPException(
                status_code=503,
                detail=f"Live camera/RTSP source '{raw}' unavailable ({exc}). Reverted to '{prev_video}'.",
            ) from exc


@router.post("/api/v1/media/upload")
async def upload_media_file(file: UploadFile = File(...)):
    clean_filename = f"upload_{uuid.uuid4().hex}_{os.path.basename(file.filename or 'video.mp4')}"
    dest_path = os.path.join(UPLOADS_DIR, clean_filename)
    await save_validated_video_upload(file, dest_path)

    try:
        activate_source(dest_path, clean_filename)
    except HTTPException:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise
    return {
        "status": "uploaded_and_active",
        "filename": clean_filename,
        "size_mb": round(os.path.getsize(dest_path) / (1024 * 1024), 2),
        "total_frames": cv_pipeline.total_frames,
    }


@router.post("/api/v1/demo/toggle_congestion")
def toggle_low_bw():
    with frame_lock:
        stream_state["low_bw_mode"] = not stream_state["low_bw_mode"]
        stream_state.pop("last_payload", None)
        return {"low_bw_mode": stream_state["low_bw_mode"]}


@router.post(
    "/api/v1/demo/reset",
    response_model=ResetDemoResponse,
    summary="1-Click Jury Demo Reset",
)
def reset_demo_state():
    with frame_lock:
        get_hitl_alerts().clear()
        db.clear_alerts()
        watchlists.clear()
        vault = get_vault()
        with vault.buffer_lock:
            vault.ring_buffer.clear()
        stream_state["low_bw_mode"] = False
        stream_state["geofence_enabled"] = False
        stream_state["drone_override"] = None
        stream_state["active_dispatch_route"] = None
        stream_state["last_valid_telemetry"] = None
        stream_state["last_valid_geospatial"] = None
        stream_state["telemetry_status"] = "NOMINAL"
        stream_state["gps_spoof_warning"] = None
        stream_state["total_frames"] = 0
        stream_state.pop("last_payload", None)
        active_name = os.path.basename(str(stream_state.get("active_video", "")))
        active_path = next(
            (os.path.join(folder, active_name) for folder in (MEDIA_DIR, UPLOADS_DIR) if os.path.isfile(os.path.join(folder, active_name))),
            os.path.join(MEDIA_DIR, "surveillance_sample_1.mp4"),
        )
        if os.path.isfile(active_path):
            stream_state["active_video"] = os.path.basename(active_path)
            try:
                cv_pipeline.open_video(active_path)
            except ValueError:
                pass
    return {"status": "reset", "active_video": stream_state["active_video"], "total_frames": 0}


@router.post("/api/v1/media/geofence")
def toggle_geofence(enabled: Optional[bool] = Form(None)):
    with frame_lock:
        stream_state["geofence_enabled"] = (
            not stream_state["geofence_enabled"] if enabled is None else bool(enabled)
        )
        stream_state.pop("last_payload", None)
        return {"geofence_enabled": stream_state["geofence_enabled"]}


@router.post("/api/v1/media/flow_overlay")
def toggle_flow_overlay(enabled: Optional[bool] = Form(None)):
    with frame_lock:
        stream_state["show_flow_overlay"] = (
            not stream_state["show_flow_overlay"] if enabled is None else bool(enabled)
        )
        stream_state.pop("last_payload", None)
        return {"show_flow_overlay": stream_state["show_flow_overlay"]}


@router.post("/api/v1/media/vision_mode")
def set_vision_mode(vision_mode: str = Form(...)):
    allowed = {"rgb", "low_light_clahe", "thermal_lut"}
    if vision_mode not in allowed:
        raise HTTPException(status_code=400, detail=f"Invalid vision_mode. Choose from {sorted(allowed)}")
    with frame_lock:
        stream_state["vision_mode"] = vision_mode
        stream_state.pop("last_payload", None)
        return {"vision_mode": stream_state["vision_mode"]}
