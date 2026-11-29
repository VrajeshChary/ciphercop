import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response

from backend.edge_pipeline import extract_appearance_profile, extract_color_descriptor
from backend.routers.auth import get_current_user
from backend.schemas import (
    AlertActionRequest,
    CapDispatchRequest,
    CapDispatchResponse,
    ErrorResponse,
    HandoverRequest,
    PurgeResponse,
)
from backend.security import MAX_WATCHLIST_IMAGE_BYTES, validate_image_bytes, validate_safe_id
from backend.state import (
    HAS_REPORTLAB,
    MEDIA_DIR,
    activate_source,
    assign_nearest_unit,
    audit_logger,
    cv_pipeline,
    db,
    frame_lock,
    generate_mission_aar_pdf,
    get_hitl_alerts,
    get_vault,
    missions,
    purge_unsealed_mission_data,
    record_deduplicated_alert,
    stream_state,
    validate_alert_transition,
    watchlists,
)

router = APIRouter(tags=["Missions & HITL"])


ALLOWED_MAOC_AGENCIES = (
    "IPCC_STATE_POLICE",
    "TRAFFIC_POLICE",
    "MEDICAL_EMS",
    "FIRE_SERVICES",
    "HYDRAA_DISASTER",
)


def _resolve_maoc_agencies(alert: Dict[str, Any], requested: Optional[list[str]] = None) -> list[str]:
    selected: list[str] = []
    if requested:
        for item in requested:
            code = str(item).strip().upper()
            if code in ALLOWED_MAOC_AGENCIES and code not in selected:
                selected.append(code)
    if not selected:
        selected = ["IPCC_STATE_POLICE"]
    if str(alert.get("type", "")).upper() == "RED_CRUSH_WARNING":
        for rec in ("IPCC_STATE_POLICE", "MEDICAL_EMS", "TRAFFIC_POLICE"):
            if rec not in selected:
                selected.append(rec)
    return selected


CAP_V12_NAMESPACE = "urn:oasis:names:tc:emergency:cap:1.2"
_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _xml_safe_text(value: Any, default: str = "") -> str:
    """Normalize text and strip illegal XML 1.0 control bytes before ElementTree serialization."""
    text = _XML_CTRL_RE.sub("", str(value if value is not None else "")).strip()
    return text if text else default


def _build_cap_v12(alert: Dict[str, Any], agencies: Optional[list[str]] = None) -> Tuple[Dict[str, Any], str, Dict[str, Any]]:
    """Build a valid OASIS CAP v1.2 JSON dictionary, XML string via ElementTree, and unit assignment."""
    alert_id = _xml_safe_text(alert.get("alert_id"), "UNKNOWN-ALERT")
    sent_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    identifier = f"CAP-{alert_id}-{int(time.time())}"
    alert_type = _xml_safe_text(alert.get("type"), "ALERT").upper()
    resolved_agencies = _resolve_maoc_agencies(alert, agencies)
    category = "Security" if ("WATCHLIST" in alert_type or "GEOFENCE" in alert_type) else "Safety"
    severity = "Severe" if (float(alert.get("confidence") or 0.0) >= 0.7 or "CRUSH" in alert_type) else "Moderate"

    last_payload = stream_state.get("last_payload") or {}
    crowd = last_payload.get("crowd") or {}
    density_val = crowd.get("density_ppm2")
    density_str = f"{density_val:.2f}" if isinstance(density_val, (int, float)) else "unavailable"
    modality_str = _xml_safe_text(
        alert.get("modality") or (last_payload.get("quality_gate") or {}).get("active_modality"),
        "Person detection",
    )

    sealed_list = get_vault().get_all_sealed_evidence()
    merkle_str = _xml_safe_text(sealed_list[-1]["merkle_root_sha256"] if sealed_list else "unsealed", "unsealed")

    drone = last_payload.get("drone") or {}
    lat = float(drone.get("lat", 17.4239))
    lon = float(drone.get("lon", 78.4738))
    unit_assignment = assign_nearest_unit(lat, lon)
    area_circle = f"{lat:.5f},{lon:.5f} 0.05"
    fov = last_payload.get("fov_polygon") or {}
    coords = (fov.get("geometry") or {}).get("coordinates")
    if coords and isinstance(coords, list) and coords[0]:
        area_polygon = " ".join(f"{pt[1]:.5f},{pt[0]:.5f}" for pt in coords[0])
    else:
        d = 0.00045
        area_polygon = (
            f"{lat - d:.5f},{lon - d:.5f} {lat - d:.5f},{lon + d:.5f} "
            f"{lat + d:.5f},{lon + d:.5f} {lat + d:.5f},{lon - d:.5f} {lat - d:.5f},{lon - d:.5f}"
        )

    title_text = _xml_safe_text(alert.get("title"), "Tactical Surveillance Alert")
    location_text = _xml_safe_text(alert.get("location"), "Hyderabad Tactical Sector")
    notes_text = _xml_safe_text(alert.get("officer_notes"), "None")

    parameters = [
        {"valueName": "density_ppm2", "value": density_str},
        {"valueName": "active_modality", "value": modality_str},
        {"valueName": "bsa63_merkle_sha256", "value": merkle_str},
        {"valueName": "assigned_unit", "value": _xml_safe_text(unit_assignment["assigned_unit"])},
        {"valueName": "distance_m", "value": str(unit_assignment["distance_m"])},
        {"valueName": "eta_sec", "value": str(unit_assignment["eta_sec"])},
        {"valueName": "maoc_agencies", "value": ",".join(resolved_agencies)},
    ]
    cap_json = {
        "identifier": identifier,
        "sender": "TGICCC-GARUDASENSE-DFR",
        "sent": sent_ts,
        "status": "Actual",
        "msgType": "Alert",
        "scope": "Public",
        "info": {
            "category": category,
            "event": title_text,
            "urgency": "Immediate",
            "severity": severity,
            "certainty": "Observed",
            "senderName": "GarudaSense DFR Command Gateway (TGICCC)",
            "headline": f"Dial 112 Dispatch: {title_text or alert_id}",
            "description": f"Officer-confirmed alert {alert_id} at {location_text}. Notes: {notes_text}",
            "parameter": parameters,
            "area": {
                "areaDesc": location_text,
                "circle": area_circle,
                "polygon": area_polygon,
            },
        },
    }

    root = ET.Element("alert", xmlns=CAP_V12_NAMESPACE)
    for tag in ("identifier", "sender", "sent", "status", "msgType", "scope"):
        el = ET.SubElement(root, tag)
        el.text = _xml_safe_text(cap_json[tag])
    info_el = ET.SubElement(root, "info")
    for tag in ("category", "event", "urgency", "severity", "certainty", "senderName", "headline", "description"):
        el = ET.SubElement(info_el, tag)
        el.text = _xml_safe_text(cap_json["info"][tag])
    for param in parameters:
        p_el = ET.SubElement(info_el, "parameter")
        vn = ET.SubElement(p_el, "valueName")
        vn.text = _xml_safe_text(param["valueName"])
        vv = ET.SubElement(p_el, "value")
        vv.text = _xml_safe_text(param["value"])
    area_el = ET.SubElement(info_el, "area")
    for tag in ("areaDesc", "circle", "polygon"):
        el = ET.SubElement(area_el, tag)
        el.text = _xml_safe_text(cap_json["info"]["area"][tag])

    xml_body = ET.tostring(root, encoding="unicode")
    cap_xml = "\n".join(['<?xml version="1.0" encoding="UTF-8"?>', xml_body])
    return cap_json, cap_xml, unit_assignment


@router.get("/api/v1/missions", summary="List active missions and operational metadata")
def list_missions():
    return list(missions.values())


@router.get("/api/v1/missions/{mission_id}/alerts", summary="List mission alerts and active telemetry snapshots")
def get_alerts(mission_id: str):
    mission_id = validate_safe_id(mission_id, "mission_id")
    return get_hitl_alerts().get(mission_id, [])


@router.post("/api/v1/missions/{mission_id}/alerts/{alert_id}/action", summary="Confirm or dismiss HITL alert under strict state-machine validation")
def action_alert(mission_id: str, alert_id: str, payload: AlertActionRequest, user: Dict = Depends(get_current_user)):
    mission_id = validate_safe_id(mission_id, "mission_id")
    alert_id = validate_safe_id(alert_id, "alert_id")
    mission_alerts = get_hitl_alerts().get(mission_id, [])
    target_alert = next((a for a in mission_alerts if a["alert_id"] == alert_id), None)
    if not target_alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    status_mapped = "OFFICER_CONFIRMED" if payload.action.upper() == "CONFIRM" else "OFFICER_DISMISSED"
    prev_status = validate_alert_transition(str(target_alert.get("status", "")), status_mapped)
    action_ts = datetime.now(timezone.utc).isoformat()
    actor = str(user.get("username", "operator"))
    target_alert["status"] = status_mapped
    target_alert["officer_action"] = payload.action.upper()
    target_alert["officer_notes"] = payload.officer_notes.strip()
    target_alert["action_taken_by"] = f"{user['full_name']} ({user['designation']})"
    target_alert["action_timestamp"] = action_ts
    db.save_alert(mission_id, target_alert)
    db.log_hitl_action(
        mission_id=mission_id,
        alert_id=alert_id,
        action=payload.action.upper(),
        status=status_mapped,
        prev_status=prev_status,
        new_status=status_mapped,
        actor=actor,
        officer_id=actor,
        officer_notes=target_alert["officer_notes"],
        action_timestamp=action_ts,
        timestamp_utc=action_ts,
        payload=target_alert,
    )
    audit_logger.info(
        "HITL_ACTION mission=%s alert=%s action=%s officer=%s",
        mission_id,
        alert_id,
        payload.action.upper(),
        user.get("username", "operator"),
    )
    return {"status": "success", "alert": target_alert}


@router.post(
    "/api/v1/alerts/{alert_id}/dispatch_cap",
    response_model=CapDispatchResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Dispatch confirmed alert to Dial-112 (OASIS CAP v1.2) with nearest FRV/2W unit",
)
def dispatch_cap_alert(alert_id: str, payload: Optional[CapDispatchRequest] = Body(default=None)):
    alert_id = validate_safe_id(alert_id, "alert_id")
    target_alert = None
    target_mission_id = None
    for m_id, mission_alerts in get_hitl_alerts().items():
        target_alert = next((a for a in mission_alerts if a["alert_id"] == alert_id), None)
        if target_alert:
            target_mission_id = target_alert.get("mission_id") or m_id
            break
    if not target_alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    curr_status = str(target_alert.get("status", "")).strip().upper()
    existing_cap_json = target_alert.get("cap_dispatch")
    existing_cap_xml = target_alert.get("cap_xml")
    # Idempotent guard: repeat CAP dispatch on an already-dispatched alert returns cached packet.
    if curr_status == "DISPATCHED_DIAL112" and existing_cap_json and existing_cap_xml:
        meta = target_alert.get("cap_dispatch_meta") or {}
        if not meta:
            params = {
                p.get("valueName"): p.get("value")
                for p in (existing_cap_json.get("info") or {}).get("parameter", [])
                if isinstance(p, dict)
            }
            agencies_raw = str(params.get("maoc_agencies", ""))
            meta = {
                "assigned_unit": params.get("assigned_unit", "FRV-HYD-112-04"),
                "distance_m": float(params.get("distance_m", 0.0)),
                "eta_sec": float(params.get("eta_sec", 0.0)),
                "maoc_agencies": [a for a in agencies_raw.split(",") if a] or ["IPCC_STATE_POLICE"],
            }
        return {
            "status": "dispatched",
            "alert_id": alert_id,
            "assigned_unit": meta["assigned_unit"],
            "distance_m": meta["distance_m"],
            "eta_sec": meta["eta_sec"],
            "maoc_agencies": meta["maoc_agencies"],
            "cap_json": existing_cap_json,
            "cap_xml": existing_cap_xml,
            "xml_download_url": f"/api/v1/alerts/{alert_id}/cap.xml",
        }

    prev_status = validate_alert_transition(curr_status, "DISPATCHED_DIAL112")
    requested_agencies = payload.agencies if payload else None
    resolved_agencies = _resolve_maoc_agencies(target_alert, requested_agencies)
    cap_json, cap_xml, unit_assignment = _build_cap_v12(target_alert, agencies=resolved_agencies)
    stream_state["active_dispatch_route"] = unit_assignment
    dispatch_ts = datetime.now(timezone.utc).isoformat()
    actor = str(target_alert.get("action_taken_by") or "operator")
    target_alert["status"] = "DISPATCHED_DIAL112"
    target_alert["cap_dispatch"] = cap_json
    target_alert["cap_xml"] = cap_xml
    target_alert["cap_dispatch_meta"] = {
        "assigned_unit": unit_assignment["assigned_unit"],
        "distance_m": unit_assignment["distance_m"],
        "eta_sec": unit_assignment["eta_sec"],
        "maoc_agencies": resolved_agencies,
    }
    if target_mission_id and target_mission_id in missions:
        db.save_alert(target_mission_id, target_alert)
        db.log_hitl_action(
            mission_id=target_mission_id,
            alert_id=alert_id,
            action="CAP_DISPATCH",
            status="DISPATCHED_DIAL112",
            prev_status=prev_status,
            new_status="DISPATCHED_DIAL112",
            actor=actor,
            officer_id=actor,
            officer_notes=f"Unit {unit_assignment['assigned_unit']} ({', '.join(resolved_agencies)})",
            action_timestamp=dispatch_ts,
            timestamp_utc=dispatch_ts,
            payload={"assigned_unit": unit_assignment["assigned_unit"], "maoc_agencies": resolved_agencies},
        )
    audit_logger.info(
        "CAP_DISPATCH alert=%s unit=%s distance_m=%s eta_sec=%s agencies=%s",
        alert_id,
        unit_assignment["assigned_unit"],
        unit_assignment["distance_m"],
        unit_assignment["eta_sec"],
        ",".join(resolved_agencies),
    )
    return {
        "status": "dispatched",
        "alert_id": alert_id,
        "assigned_unit": unit_assignment["assigned_unit"],
        "distance_m": unit_assignment["distance_m"],
        "eta_sec": unit_assignment["eta_sec"],
        "maoc_agencies": resolved_agencies,
        "cap_json": cap_json,
        "cap_xml": cap_xml,
        "xml_download_url": f"/api/v1/alerts/{alert_id}/cap.xml",
    }


@router.get("/api/v1/alerts/{alert_id}/cap.xml", summary="Export OASIS CAP v1.2 XML alert payload")
def download_cap_xml(alert_id: str):
    alert_id = validate_safe_id(alert_id, "alert_id")
    target_alert = None
    for mission_alerts in get_hitl_alerts().values():
        target_alert = next((a for a in mission_alerts if a["alert_id"] == alert_id), None)
        if target_alert:
            break
    if not target_alert or not target_alert.get("cap_xml"):
        raise HTTPException(status_code=404, detail="CAP v1.2 dispatch not found for this alert.")
    return Response(
        content=target_alert["cap_xml"],
        media_type="application/xml; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Dial112_CAPv12_{alert_id}.xml"'},
    )


@router.get("/api/v1/missions/{mission_id}/watchlist", summary="List enrolled Re-ID watchlist targets for mission")
def get_watchlist(mission_id: str):
    mission_id = validate_safe_id(mission_id, "mission_id")
    wl = watchlists.get(mission_id, {})
    return list(wl.values())


@router.post("/api/v1/missions/{mission_id}/watchlist", summary="Enroll Re-ID target photo onto mission watchlist")
async def add_watchlist_target(
    mission_id: str,
    target_id: str = Form(...),
    target_name: str = Form(...),
    upper_color: str = Form("Navy Blue"),
    lower_color: str = Form("Black Denim"),
    bag_type: str = Form("None"),
    fir_reference: str = Form(""),
    file: Optional[UploadFile] = File(None),
):
    mission_id = validate_safe_id(mission_id, "mission_id")
    target_id = validate_safe_id(target_id, "target_id")
    clean_name = target_name.strip()
    clean_upper = upper_color.strip()
    clean_lower = lower_color.strip()
    clean_bag = bag_type.strip() or "None"
    clean_fir = fir_reference.strip()
    if not clean_name:
        raise HTTPException(status_code=422, detail="target_name must not be empty or whitespace.")
    if not clean_upper or not clean_lower:
        raise HTTPException(status_code=422, detail="upper_color and lower_color must not be empty or whitespace.")
    if mission_id not in watchlists:
        watchlists[mission_id] = {}

    color_profile = None
    img = None
    if file:
        content = await file.read(MAX_WATCHLIST_IMAGE_BYTES + 1)
        validate_image_bytes(content)
        try:
            nparr = np.frombuffer(content, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        except Exception:
            img = None
        if img is None or img.size == 0:
            return JSONResponse(
                status_code=422,
                content={
                    "error": "CORRUPT_IMAGE",
                    "detail": "Uploaded image could not be decoded.",
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                },
            )
        color_profile = extract_color_descriptor(img)

    appearance_profile = extract_appearance_profile(img, upper_color=clean_upper, lower_color=clean_lower)
    record = {
        "target_id": target_id,
        "target_name": clean_name,
        "upper_color": clean_upper,
        "lower_color": clean_lower,
        "bag_type": clean_bag,
        "fir_reference": clean_fir,
        "color_profile": color_profile,
        "appearance_profile": appearance_profile,
        "registered_at": datetime.now(timezone.utc).isoformat(),
    }
    watchlists[mission_id][target_id] = record
    return {"status": "registered", "target": record}


@router.post("/api/v1/missions/{mission_id}/handover", summary="Execute cross-drone suspect track handover")
def handover_drone_reid(mission_id: str, req: HandoverRequest):
    mission_id = validate_safe_id(mission_id, "mission_id")
    if mission_id not in missions:
        raise HTTPException(status_code=404, detail="Mission not found")
    safe_name = Path(req.target_video).name
    dest_path = Path(MEDIA_DIR) / safe_name
    if not dest_path.is_file():
        raise HTTPException(status_code=404, detail=f"Target video {safe_name} not found")

    mission_wl = watchlists.setdefault(mission_id, {})
    existing = mission_wl.get(req.track_id)
    appearance = cv_pipeline.get_track_appearance(req.track_id)
    if appearance is None and existing and existing.get("appearance_profile"):
        appearance = existing["appearance_profile"]
    if appearance is None:
        appearance = extract_appearance_profile(None, upper_color="Navy Blue", lower_color="Black")

    handover_target_id = f"HANDOVER-{req.to_drone_id}-{req.track_id}"
    handover_record = {
        "target_id": handover_target_id,
        "target_name": f"Handover {req.track_id} ({req.from_drone_id} -> {req.to_drone_id})",
        "upper_color": existing.get("upper_color", "Extracted HSV") if existing else "Extracted HSV",
        "lower_color": existing.get("lower_color", "Extracted HSV") if existing else "Extracted HSV",
        "bag_type": existing.get("bag_type", "None") if existing else "None",
        "fir_reference": f"HANDOVER-{req.from_drone_id}-{req.to_drone_id}",
        "color_profile": existing.get("color_profile") if existing else None,
        "appearance_profile": appearance,
        "registered_at": datetime.now(timezone.utc).isoformat(),
    }
    mission_wl[handover_target_id] = handover_record

    activate_source(dest_path, safe_name)
    with frame_lock:
        stream_state["drone_override"] = {
            "drone_id": req.to_drone_id,
            "lat": 17.4285,
            "lon": 78.4692,
            "alt_m": 58.0,
            "pitch_deg": -32.0,
            "yaw_deg": 210.0,
            "battery_pct": 89,
            "speed_mps": 6.4,
        }
        stream_state.pop("last_payload", None)

    event = record_deduplicated_alert(
        mission_id,
        "DRONE_HANDOVER",
        handover_target_id,
        {
            "alert_id": f"ALRT-HO-{int(time.time())}",
            "mission_id": mission_id,
            "target_id": handover_target_id,
            "type": "DRONE_HANDOVER",
            "title": f"Cross-Drone Re-ID Handover: {req.from_drone_id} -> {req.to_drone_id} ({req.track_id})",
            "modality": "HSV Appearance Re-ID Handover",
            "confidence": 1.0,
            "status": "PENDING_CONFIRMATION",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "location": f"{req.to_drone_id} Sector · {safe_name}",
        },
    )
    return {
        "status": "handed_over",
        "from_drone_id": req.from_drone_id,
        "to_drone_id": req.to_drone_id,
        "target_video": safe_name,
        "handover_target": handover_record,
        "event": event,
        "drone": stream_state["drone_override"],
    }


@router.get("/api/v1/missions/{mission_id}/aar.pdf", summary="Generate mission After-Action Report (AAR) PDF with HITL audit trail")
def download_mission_aar_pdf(mission_id: str):
    mission_id = validate_safe_id(mission_id, "mission_id")
    if not HAS_REPORTLAB:
        raise HTTPException(status_code=501, detail="PDF generation requires ReportLab.")
    if mission_id not in missions:
        raise HTTPException(status_code=404, detail="Mission not found")

    mission_info = missions[mission_id]
    mission_alerts = list(get_hitl_alerts().get(mission_id, []))
    alerts_by_id = {a.get("alert_id"): a for a in mission_alerts if a.get("alert_id")}
    audit_rows = list(reversed(db.load_hitl_audit_log(mission_id)))
    events = []
    logged_alert_ids = set()
    for row in audit_rows:
        aid = str(row.get("alert_id", ""))
        logged_alert_ids.add(aid)
        prev_st = str(row.get("prev_status") or "").strip()
        new_st = str(row.get("new_status") or row.get("status") or "").strip()
        actor = str(row.get("actor") or row.get("officer_id") or "operator")
        ts = str(row.get("timestamp_utc") or row.get("action_timestamp") or "")
        transition_str = f"{prev_st} -> {new_st}" if prev_st else new_st
        summary = f"{transition_str} · Action: {row.get('action', '')} · Actor: {actor}"
        if row.get("officer_notes"):
            summary += f" (Note: {row['officer_notes']})"
        alert_obj = alerts_by_id.get(aid) or {}
        type_label = alert_obj.get("type", row.get("action", "AUDIT"))
        events.append({
            "timestamp": ts,
            "type_id": f"{type_label} / {aid}",
            "summary": summary,
        })

    for a in sorted(mission_alerts, key=lambda x: x.get("timestamp_utc", "")):
        if a.get("alert_id") in logged_alert_ids:
            continue
        cap = a.get("cap_dispatch") or {}
        cap_params = {p["valueName"]: p["value"] for p in (cap.get("info") or {}).get("parameter", [])}
        summary = f"{a.get('status')} · {a.get('title')}"
        if a.get("officer_notes"):
            summary += f" (Note: {a['officer_notes']})"
        if cap_params.get("assigned_unit"):
            summary += f" | CAP Unit: {cap_params['assigned_unit']} (ETA {cap_params.get('eta_sec', '?')}s)"
        events.append({
            "timestamp": a.get("action_timestamp") or a.get("timestamp_utc", ""),
            "type_id": f"{a.get('type', 'ALERT')} / {a.get('alert_id', '')}",
            "summary": summary,
        })

    sealed = [s for s in get_vault().get_all_sealed_evidence() if s.get("mission_id") == mission_id]
    mission_data = {
        "mission_id": mission_id,
        "purpose_code": "TGICCC-SMART-SAFETY-2026",
        "started_utc": mission_info.get("created_at", ""),
        "exported_utc": datetime.now(timezone.utc).isoformat(),
        "events": events,
        "sealed_evidence": sealed,
    }
    buffer = BytesIO()
    generate_mission_aar_pdf(mission_data, buffer)
    return Response(
        content=buffer.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="GarudaSense_AAR_{mission_id}.pdf"'},
    )


@router.post(
    "/api/v1/missions/{mission_id}/purge_unsealed",
    response_model=PurgeResponse,
    responses={404: {"model": ErrorResponse}},
    summary="DPDP data-minimization purge of unsealed frames & unconfirmed alerts",
)
def purge_unsealed(mission_id: str):
    mission_id = validate_safe_id(mission_id, "mission_id")
    if mission_id not in missions:
        raise HTTPException(status_code=404, detail="Mission not found")
    return purge_unsealed_mission_data(mission_id)
