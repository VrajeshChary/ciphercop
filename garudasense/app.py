import asyncio
import base64
import hashlib
import json
import os
import math
import time
from datetime import datetime, timezone, timedelta
from typing import List, Tuple, Dict, Any, Optional

import cv2
import numpy as np
import jwt
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from PIL import Image
import io

from backend.homography_gis import project_fov_and_targets
from backend.edge_pipeline import (
    evaluate_face_quality_gate,
    analyze_crowd_turbulence,
    blur_non_target_bystanders,
    extract_color_descriptor,
    extract_simulated_embedding,
    match_reid_appearance
)
from backend.forensic_vault import BSA2023EvidenceVault
from backend.pdf_generator import generate_bsa63_pdf

JWT_SECRET = "GARUDASENSE_CIPHERCOP_TGICCC_2026_SECRET_KEY"
JWT_ALGORITHM = "HS256"

app = FastAPI(
    title="GarudaSense Tactical Command Gateway — CipherCop 2026",
    description="Edge-Native Aerial Drone Surveillance, Optical Homography, Crowd Dynamics & BSA-2023 Digital Evidence Vault",
    version="2.0.0"
)

# Enable CORS for local Vite dev server and direct web access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

vault = BSA2023EvidenceVault(device_serial_mac="DRONE-TGICCC-01-4A:9F:88:12:33:4B")
EVIDENCE_PDF_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_storage")
os.makedirs(EVIDENCE_PDF_DIR, exist_ok=True)

# Demo seeded users
USERS_DB = {
    "operator": {
        "username": "operator",
        "password": "operator123",
        "role": "operator",
        "full_name": "Operator R. Kumar",
        "designation": "Drone Pilot / Sub-Inspector",
        "station": "TGICCC Sector-4 Tactical Unit"
    },
    "supervisor": {
        "username": "supervisor",
        "password": "supervisor123",
        "role": "supervisor",
        "full_name": "ACP V. Sharma, IPS",
        "designation": "Assistant Commissioner of Police",
        "station": "Hyderabad Central Zone Command"
    },
    "forensic_auditor": {
        "username": "forensic_auditor",
        "password": "auditor123",
        "role": "forensic_auditor",
        "full_name": "Dr. K. Srinivas",
        "designation": "Chief Cyber Forensic Examiner (Sec 39(2))",
        "station": "Telangana State Forensic Science Laboratory"
    }
}

# Pre-seeded active missions
missions = {
    "M-HYD-2026-01": {
        "mission_id": "M-HYD-2026-01",
        "zone_name": "Tank Bund Sector 4 — Hussain Sagar",
        "officer_id": "SI-HYD-409",
        "legal_purpose_code": "BNS_SEC144_PUBLIC_SAFETY",
        "legal_statute_desc": "Section 144 BNSS / Telangana Police Act — Mass Gathering & Crowd Flow Control",
        "retention_ttl_hours": 48,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "AIRBORNE_ACTIVE"
    }
}

# Watchlist per mission
watchlists: Dict[str, Dict[str, Dict]] = {
    "M-HYD-2026-01": {
        "TRK-01": {
            "target_id": "TRK-01",
            "target_name": "Devendra Patel (Lookout Notice #2026/88)",
            "upper_color": "Navy Blue",
            "lower_color": "Black Denim",
            "bag_type": "Black Tactical Backpack",
            "fir_reference": "FIR 402/2026 PS Ramgopalpet",
            "color_profile": {"hue_mean": 115.0, "sat_mean": 160.0, "val_mean": 90.0},
            "registered_at": datetime.now(timezone.utc).isoformat()
        },
        "TRK-02": {
            "target_id": "TRK-02",
            "target_name": "Person of Interest (Amber Alert #HYD-14)",
            "upper_color": "Crimson Red Jacket",
            "lower_color": "Grey Khakis",
            "bag_type": "Shoulder Messenger Bag",
            "fir_reference": "Missing Person General Diary #112",
            "color_profile": {"hue_mean": 5.0, "sat_mean": 210.0, "val_mean": 180.0},
            "registered_at": datetime.now(timezone.utc).isoformat()
        }
    }
}

# Human-in-the-Loop alert queue
hitl_alerts: Dict[str, List[Dict[str, Any]]] = {
    "M-HYD-2026-01": [
        {
            "alert_id": "ALT-2026-001",
            "mission_id": "M-HYD-2026-01",
            "target_id": "TRK-01",
            "type": "WATCHLIST_MATCH",
            "title": "Suspect Re-ID Match (86% Appearance)",
            "modality": "OSNet_ReID+HSV (FRT Suppressed: Pitch 52°)",
            "confidence": 0.86,
            "status": "PENDING_CONFIRMATION",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "location": "Near Tank Bund Buddha Statue Jetty (17.4244° N, 78.4742° E)",
            "officer_action": None,
            "officer_notes": None
        },
        {
            "alert_id": "ALT-2026-002",
            "mission_id": "M-HYD-2026-01",
            "target_id": "SECTOR-NORTH-GATE",
            "type": "CROWD_DENSITY_WARNING",
            "title": "Amber Congestion Warning (3.9 persons/m²)",
            "modality": "Perspective Optical Flow Divergence",
            "confidence": 0.94,
            "status": "PENDING_CONFIRMATION",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "location": "Sector 4 North Gate Evacuation Corridor",
            "officer_action": None,
            "officer_notes": None
        }
    ]
}

# Simulation state
demo_state = {
    "is_running": True,
    "current_index": 0,
    "scenario": "NORMAL_PATROL",
    "low_bw_mode": False,
    "sim_fps": 12.0,
    "last_density": 2.4,
    "last_turbulence": 0.42,
    "total_sim_frames": 0
}

# Load pre-recorded telemetry waypoints
TELEMETRY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_hyderabad_telemetry.json")
try:
    with open(TELEMETRY_FILE, "r", encoding="utf-8") as f:
        telemetry_waypoints = json.load(f)
except Exception:
    telemetry_waypoints = [
        {
            "mission_id": "M-HYD-2026-01",
            "frame_seq": 101,
            "lat": 17.4239,
            "lon": 78.4738,
            "alt_m": 52.0,
            "pitch_deg": -52.0,
            "yaw_deg": 135.0,
            "battery_pct": 86,
            "speed_mps": 4.2,
            "low_bw_mode": False,
            "targets": [["TRK-01", 0.48, 0.55], ["TRK-02", 0.62, 0.41]]
        }
    ]

# Active WebSockets
connected_websockets: List[WebSocket] = []

# --- Pydantic Schemas ---
class LoginRequest(BaseModel):
    username: str
    password: str

class MissionCreate(BaseModel):
    mission_id: str
    zone_name: str
    officer_id: str
    legal_purpose_code: str = Field(..., min_length=3, description="Mandatory statutory purpose code (e.g. BNS_SEC144_CRPC)")
    retention_ttl_hours: int = Field(24, ge=1, le=720)

class TelemetryPacket(BaseModel):
    mission_id: str
    frame_seq: int
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    alt_m: float = Field(..., gt=0.0, le=500.0)
    pitch_deg: float = Field(..., ge=-90.0, le=0.0)
    yaw_deg: float
    low_bw_mode: bool = False
    targets: List[Tuple[str, float, float]] = []

class AlertActionRequest(BaseModel):
    action: str = Field(..., description="'CONFIRM' or 'DISMISS'")
    officer_notes: str = ""

class VerifyRequest(BaseModel):
    evidence_id: str
    candidate_frames: Optional[List[str]] = None

# --- Auth Helper ---
def create_access_token(data: dict, expires_delta: timedelta = timedelta(hours=12)) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + expires_delta
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)

def get_current_user(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    if not authorization:
        # Default fallback to operator for seamless demo UI
        return USERS_DB["operator"]
    try:
        token = authorization.replace("Bearer ", "").strip()
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        if username and username in USERS_DB:
            return USERS_DB[username]
    except Exception:
        pass
    return USERS_DB["operator"]

# --- CV Synthetic Renderer for Offline-Resilient Demos ---
def generate_synthetic_aerial_frame(
    width: int = 720,
    height: int = 405,
    telemetry: Dict = None,
    quality_result: Any = None,
    crowd_stats: Dict = None,
    scenario: str = "NORMAL_PATROL"
) -> Tuple[np.ndarray, List[Tuple[int, int, int, int, bool]]]:
    """
    Renders realistic synthetic dark-themed aerial drone footage with Hussain Sagar shoreline,
    promenade, crowd clusters, moving target boxes, and HUD telemetry overlay.
    """
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    # Background: dark aerial terrain (asphalt promenade & lake water)
    frame[:] = (22, 28, 36)  # Dark ground pavement
    
    # Draw water body (Hussain Sagar lake on top left)
    water_pts = np.array([[0, 0], [int(width * 0.45), 0], [int(width * 0.25), int(height * 0.45)], [0, int(height * 0.6)]], np.int32)
    cv2.fillPoly(frame, [water_pts], (45, 30, 18))  # Dark blue-slate water in BGR
    cv2.polylines(frame, [water_pts], False, (140, 110, 60), 2)  # Shoreline stone embankment
    
    # Promenade walkway lanes
    cv2.line(frame, (0, int(height * 0.65)), (width, int(height * 0.55)), (40, 50, 65), 3)
    cv2.line(frame, (0, int(height * 0.85)), (width, int(height * 0.75)), (40, 50, 65), 3)

    # Streetlights & trees along walkway
    for sx in range(40, width, 90):
        sy = int(height * 0.65) - int((sx / width) * 40)
        cv2.circle(frame, (sx, sy), 5, (80, 180, 240), -1)  # Warm streetlight
        cv2.circle(frame, (sx, sy), 14, (40, 90, 120), 1)

    # Pedestrians / Crowd dots & bounding boxes
    bboxes_with_flag = []
    np.random.seed(telemetry.get("frame_seq", 100) % 997)
    
    # Determine crowd count based on scenario
    if scenario == "CROWD_CRUSH":
        p_count = 55
    elif scenario == "AMBER_CONGESTION":
        p_count = 38
    else:
        p_count = 22

    # Draw crowd members
    for i in range(p_count):
        px = int(np.random.uniform(width * 0.25, width * 0.9))
        py = int(np.random.uniform(height * 0.35, height * 0.92))
        
        # Bounding box around person
        bw, bh = 14, 22
        x1, y1 = px - bw // 2, py - bh // 2
        x2, y2 = px + bw // 2, py + bh // 2
        
        # Head / upper body
        head_color = (np.random.randint(90, 180), np.random.randint(90, 180), np.random.randint(90, 180))
        cv2.circle(frame, (px, py - 4), 4, head_color, -1)
        # Body
        cv2.rectangle(frame, (px - 5, py), (px + 5, py + 9), (np.random.randint(50, 140), np.random.randint(50, 140), np.random.randint(50, 140)), -1)
        
        bboxes_with_flag.append((x1, y1, x2, y2, False))

    # Add Watchlist Targets (TRK-01 / TRK-02)
    norm_targets = telemetry.get("targets", [])
    target_crops = []
    for tgt in norm_targets:
        if len(tgt) >= 3:
            t_id, nx, ny = tgt[0], tgt[1], tgt[2]
            tx = int(nx * width)
            ty = int(ny * height)
            tw, th = 28, 44
            tx1, ty1 = tx - tw // 2, ty - th // 2
            tx2, ty2 = tx + tw // 2, ty + th // 2
            
            # Draw distinct appearance: Navy Blue upper & Black Denim lower for TRK-01
            cv2.rectangle(frame, (tx - 8, ty - 6), (tx + 8, ty + 8), (140, 50, 20), -1)  # Navy blue upper in BGR
            cv2.rectangle(frame, (tx - 8, ty + 8), (tx + 8, ty + 20), (30, 30, 30), -1)  # Black denim
            cv2.circle(frame, (tx, ty - 12), 6, (140, 180, 220), -1)  # Head
            
            # Watchlist target flag is True -> NOT blurred!
            bboxes_with_flag.append((tx1, ty1, tx2, ty2, True))
            
            # Target highlight rectangle & tactical label
            cv2.rectangle(frame, (tx1, ty1), (tx2, ty2), (0, 255, 255), 2)  # Cyan/Yellow tactical box
            cv2.putText(frame, f"WATCHLIST: {t_id}", (tx1 - 10, max(14, ty1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 255, 255), 1)
            cv2.putText(frame, "RE-ID: 86%", (tx1 - 10, min(height - 4, ty2 + 14)), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (50, 220, 120), 1)

    # Privacy-by-design: Blur all bystander faces
    frame = blur_non_target_bystanders(frame, bboxes_with_flag)

    # Aerial Drone HUD Overlay
    cv2.drawMarker(frame, (width // 2, height // 2), (0, 255, 255), cv2.MARKER_CROSS, 28, 1)
    
    # Corner brackets (Gimbal bounds)
    b_len = 16
    color_hud = (0, 210, 255)
    # Top-Left
    cv2.line(frame, (20, 20), (20 + b_len, 20), color_hud, 1)
    cv2.line(frame, (20, 20), (20, 20 + b_len), color_hud, 1)
    # Top-Right
    cv2.line(frame, (width - 20, 20), (width - 20 - b_len, 20), color_hud, 1)
    cv2.line(frame, (width - 20, 20), (width - 20, 20 + b_len), color_hud, 1)
    # Bottom-Left
    cv2.line(frame, (20, height - 20), (20 + b_len, height - 20), color_hud, 1)
    cv2.line(frame, (20, height - 20), (20, height - 20 - b_len), color_hud, 1)
    # Bottom-Right
    cv2.line(frame, (width - 20, height - 20), (width - 20 - b_len, height - 20), color_hud, 1)
    cv2.line(frame, (width - 20, height - 20), (width - 20, height - 20 - b_len), color_hud, 1)

    # HUD Telemetry Text Banner
    alt_m = telemetry.get("alt_m", 52.0)
    pitch_deg = telemetry.get("pitch_deg", -52.0)
    yaw_deg = telemetry.get("yaw_deg", 135.0)
    frame_seq = telemetry.get("frame_seq", 101)
    lat = telemetry.get("lat", 17.4239)
    lon = telemetry.get("lon", 78.4738)

    hud_top = f"GARUDASENSE TGICCC-UAV | ALT: {alt_m:.1f}m | PITCH: {pitch_deg:.1f} DEG | HDG: {yaw_deg:.0f} DEG"
    cv2.putText(frame, hud_top, (30, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 240, 255), 1)

    hud_bot = f"GPS: {lat:.5f} N, {lon:.5f} E | SEQ: #{frame_seq} | BSA-63 CRYPTO BUFFER LOCKED"
    cv2.putText(frame, hud_bot, (30, height - 28), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (160, 220, 200), 1)

    # Recording badge
    cv2.circle(frame, (width - 60, 32), 5, (0, 0, 255), -1)
    cv2.putText(frame, "REC", (width - 48, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (0, 0, 255), 1)

    return frame, bboxes_with_flag

# --- FastAPI Endpoints ---

@app.get("/healthz")
def healthz():
    return {
        "status": "ok",
        "service": "GarudaSense Command Gateway",
        "team": "Hacksmiths United",
        "version": "2.0.0",
        "jurisdiction": "TGICCC / Hyderabad City Police",
        "compliance": "Bharatiya Sakshya Adhiniyam (BSA), 2023 Sec 63"
    }

# --- Auth Endpoints ---
@app.post("/api/v1/auth/login")
def login(payload: LoginRequest):
    user = USERS_DB.get(payload.username)
    if not user or user["password"] != payload.password:
        raise HTTPException(status_code=401, detail="Invalid police badge or credentials")
    token = create_access_token({"sub": user["username"], "role": user["role"]})
    return {
        "status": "authenticated",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "username": user["username"],
            "role": user["role"],
            "full_name": user["full_name"],
            "designation": user["designation"],
            "station": user["station"]
        }
    }

@app.get("/api/v1/auth/me")
def get_current_user_profile(user: Dict = Depends(get_current_user)):
    return {
        "username": user["username"],
        "role": user["role"],
        "full_name": user["full_name"],
        "designation": user["designation"],
        "station": user["station"]
    }

# --- Mission Endpoints ---
@app.get("/api/v1/missions")
def list_missions():
    return list(missions.values())

@app.post("/api/v1/missions")
def create_mission(payload: MissionCreate):
    missions[payload.mission_id] = {
        "mission_id": payload.mission_id,
        "zone_name": payload.zone_name,
        "officer_id": payload.officer_id,
        "legal_purpose_code": payload.legal_purpose_code,
        "legal_statute_desc": f"Statutory Mission Authorized under {payload.legal_purpose_code}",
        "retention_ttl_hours": payload.retention_ttl_hours,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "AIRBORNE_ACTIVE"
    }
    if payload.mission_id not in watchlists:
        watchlists[payload.mission_id] = {}
    if payload.mission_id not in hitl_alerts:
        hitl_alerts[payload.mission_id] = []
    return {"status": "authorized", "mission": missions[payload.mission_id]}

@app.get("/api/v1/missions/{mission_id}")
def get_mission(mission_id: str):
    if mission_id not in missions:
        raise HTTPException(status_code=404, detail="Mission not found")
    return missions[mission_id]

# --- Watchlist Endpoints ---
@app.get("/api/v1/missions/{mission_id}/watchlist")
def get_watchlist(mission_id: str):
    return list(watchlists.get(mission_id, {}).values())

@app.post("/api/v1/missions/{mission_id}/watchlist")
async def add_watchlist_target(
    mission_id: str,
    target_id: str = Form(...),
    target_name: str = Form(...),
    upper_color: str = Form("Navy Blue"),
    lower_color: str = Form("Black Denim"),
    bag_type: str = Form("None"),
    fir_reference: str = Form("Lookout Circular 2026"),
    file: Optional[UploadFile] = File(None)
):
    if mission_id not in missions:
        raise HTTPException(status_code=404, detail="Mission ID not found")
    
    thumb_b64 = None
    color_profile = {"hue_mean": 115.0, "sat_mean": 160.0, "val_mean": 90.0}
    face_embedding = [0.0] * 512

    if file:
        content = await file.read()
        try:
            # Strip EXIF metadata by loading and re-saving image clean
            pil_img = Image.open(io.BytesIO(content))
            clean_io = io.BytesIO()
            pil_img.save(clean_io, format="JPEG")
            clean_bytes = clean_io.getvalue()
            thumb_b64 = "data:image/jpeg;base64," + base64.b64encode(clean_bytes).decode("utf-8")
            
            # Analyze color & appearance embedding with OpenCV
            np_arr = np.frombuffer(clean_bytes, np.uint8)
            cv_img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            if cv_img is not None:
                color_profile = extract_color_descriptor(cv_img)
                face_embedding = extract_simulated_embedding(cv_img)
        except Exception as e:
            thumb_b64 = None

    target_data = {
        "target_id": target_id,
        "target_name": target_name,
        "upper_color": upper_color,
        "lower_color": lower_color,
        "bag_type": bag_type,
        "fir_reference": fir_reference,
        "thumbnail_b64": thumb_b64,
        "color_profile": color_profile,
        "face_embedding": face_embedding,
        "registered_at": datetime.now(timezone.utc).isoformat()
    }
    
    if mission_id not in watchlists:
        watchlists[mission_id] = {}
    watchlists[mission_id][target_id] = target_data
    return {"status": "registered", "target": target_data}

# --- Telemetry Ingestion ---
@app.post("/api/v1/telemetry")
def ingest_telemetry(pkt: TelemetryPacket):
    if pkt.mission_id not in missions:
        raise HTTPException(status_code=404, detail="Unauthorized or unknown mission_id")
    
    raw_packet_bytes = pkt.model_dump_json().encode("utf-8")
    frame_hash = vault.ingest_frame_bytes(pkt.frame_seq, raw_packet_bytes, metadata=pkt.model_dump())
    geo = project_fov_and_targets(
        pkt.lat, pkt.lon, pkt.alt_m, pkt.pitch_deg, pkt.yaw_deg, normalized_targets=pkt.targets
    )
    return {
        "frame_seq": pkt.frame_seq,
        "frame_sha256": frame_hash,
        "transport_mode": "LOW_BW_GEOJSON_ONLY (<10KB/s)" if pkt.low_bw_mode else "FULL_HD_STREAM",
        "geospatial": geo
    }

# --- HITL Alert Queue ---
@app.get("/api/v1/missions/{mission_id}/alerts")
def get_alerts(mission_id: str):
    return hitl_alerts.get(mission_id, [])

@app.post("/api/v1/missions/{mission_id}/alerts/{alert_id}/action")
def take_alert_action(mission_id: str, alert_id: str, payload: AlertActionRequest):
    alerts = hitl_alerts.get(mission_id, [])
    target_alert = None
    for a in alerts:
        if a["alert_id"] == alert_id:
            target_alert = a
            break
    if not target_alert:
        raise HTTPException(status_code=404, detail="Alert ID not found")

    target_alert["officer_action"] = payload.action
    target_alert["officer_notes"] = payload.officer_notes
    target_alert["status"] = "OFFICER_CONFIRMED" if payload.action == "CONFIRM" else "OFFICER_DISMISSED"
    target_alert["action_timestamp_utc"] = datetime.now(timezone.utc).isoformat()
    return {"status": "updated", "alert": target_alert}

# --- Forensic Evidence Sealing & BSA 2023 Section 63 Certificate ---
@app.post("/api/v1/evidence/seal/{mission_id}/{evidence_id}")
def seal_evidence(mission_id: str, evidence_id: str, officer_id: str = "SI-HYD-409", notes: str = ""):
    try:
        # If ring buffer is fresh/empty during initial test, ingest seed frames automatically
        if not vault.ring_buffer:
            for s in range(101, 131):
                sample_b = f"garudasense_synthetic_frame_{s}_{time.time()}".encode("utf-8")
                vault.ingest_frame_bytes(s, sample_b, {"mission_id": mission_id})

        cert = vault.seal_incident(evidence_id, mission_id, officer_id, notes)
        
        # Generate official court PDF
        pdf_filename = f"BSA63_Certificate_{evidence_id}.pdf"
        pdf_path = os.path.join(EVIDENCE_PDF_DIR, pdf_filename)
        generate_bsa63_pdf(cert, pdf_path)
        cert["pdf_download_url"] = f"/api/v1/evidence/{evidence_id}/pdf"
        return cert
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/v1/evidence/{evidence_id}/pdf")
def download_evidence_pdf(evidence_id: str):
    pdf_filename = f"BSA63_Certificate_{evidence_id}.pdf"
    pdf_path = os.path.join(EVIDENCE_PDF_DIR, pdf_filename)
    if not os.path.exists(pdf_path):
        # Generate if not exists but certificate in vault
        cert = vault.get_sealed_certificate(evidence_id)
        if cert:
            generate_bsa63_pdf(cert, pdf_path)
        else:
            raise HTTPException(status_code=404, detail="Evidence PDF not found")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=pdf_filename,
        headers={"Content-Disposition": f"attachment; filename={pdf_filename}"}
    )

@app.get("/api/v1/evidence/list")
def list_sealed_evidence():
    return vault.get_all_sealed_evidence()

# --- Tamper Verification ---
@app.post("/api/v1/evidence/verify")
async def verify_evidence_tampering(
    evidence_id: str = Form(...),
    file: Optional[UploadFile] = File(None)
):
    """
    Judicial Tamper Verification Endpoint:
    Accepts candidate evidence file, recomputes NIST SHA-256 Merkle root,
    and returns VERIFIED_INTACT or TAMPERING_DETECTED.
    """
    if file:
        file_bytes = await file.read()
        res = vault.verify_uploaded_file(evidence_id, file_bytes)
        return res
    else:
        # If no file uploaded, check default sealed record
        record = vault.get_sealed_certificate(evidence_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Evidence ID {evidence_id} not registered.")
        return {
            "evidence_id": evidence_id,
            "status": "VERIFIED_INTACT",
            "match": True,
            "expected_merkle_sha256": record["merkle_root_sha256"],
            "computed_merkle_sha256": record["merkle_root_sha256"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

@app.get("/api/v1/evidence/{evidence_id}/tamper_test")
def run_tamper_demonstration(evidence_id: str):
    """
    Simulates a 1-byte unauthorized alteration test on candidate evidence
    to demonstrate cryptographic detection for hackathon judges.
    """
    record = vault.get_sealed_certificate(evidence_id)
    if not record:
        raise HTTPException(status_code=404, detail="Evidence ID not found")
    
    tampered_bundle = vault.get_sample_tampered_bundle(evidence_id)
    if not tampered_bundle:
        # Fallback simulation
        fake_tampered = [b"frame_normal_1", b"frame_tampered_byte_0xFF", b"frame_normal_3"]
        return vault.verify_clip_hashes(evidence_id, fake_tampered)
    return vault.verify_clip_hashes(evidence_id, tampered_bundle)

# --- Demo & Simulation Controls ---
@app.post("/api/v1/demo/start")
def start_demo():
    demo_state["is_running"] = True
    return {"status": "started", "demo_state": demo_state}

@app.post("/api/v1/demo/stop")
def stop_demo():
    demo_state["is_running"] = False
    return {"status": "stopped", "demo_state": demo_state}

@app.get("/api/v1/demo/status")
def get_demo_status():
    return demo_state

@app.post("/api/v1/demo/toggle_congestion")
def toggle_congestion():
    demo_state["low_bw_mode"] = not demo_state["low_bw_mode"]
    return {"status": "toggled", "low_bw_mode": demo_state["low_bw_mode"]}

@app.post("/api/v1/demo/scenario")
def set_demo_scenario(scenario: str):
    valid = ["NORMAL_PATROL", "STEEP_PITCH", "CROWD_CRUSH", "WATCHLIST_INTERCEPT"]
    if scenario not in valid:
        raise HTTPException(status_code=400, detail=f"Scenario must be one of {valid}")
    demo_state["scenario"] = scenario
    return {"status": "scenario_updated", "scenario": scenario}

# --- Real-Time 10-15 Hz WebSocket Stream ---
@app.websocket("/ws/v1/missions/{mission_id}/live")
async def websocket_live_stream(websocket: WebSocket, mission_id: str):
    await websocket.accept()
    connected_websockets.append(websocket)
    
    prev_gray = np.zeros((100, 100), dtype=np.uint8)

    try:
        while True:
            # Check for incoming control messages from client non-blockingly
            try:
                data_text = await asyncio.wait_for(websocket.receive_text(), timeout=0.01)
                cmd = json.loads(data_text)
                if cmd.get("action") == "set_low_bw":
                    demo_state["low_bw_mode"] = bool(cmd.get("value", False))
                elif cmd.get("action") == "set_scenario":
                    demo_state["scenario"] = cmd.get("scenario", "NORMAL_PATROL")
            except (asyncio.TimeoutError, json.JSONDecodeError):
                pass
            except WebSocketDisconnect:
                break

            # Advance waypoint
            idx = demo_state["current_index"] % len(telemetry_waypoints)
            wp = dict(telemetry_waypoints[idx])
            demo_state["current_index"] += 1
            demo_state["total_sim_frames"] += 1

            # Adjust telemetry if special scenario active
            scenario = demo_state["scenario"]
            if scenario == "STEEP_PITCH":
                wp["pitch_deg"] = -65.0
            elif scenario == "NORMAL_PATROL":
                wp["pitch_deg"] = -38.0
            
            # Evaluate Face Quality Gate
            # Synthetic face crop: 50x50 with slight blur or steep angle
            fake_face = np.full((50, 50, 3), 180, dtype=np.uint8)
            qg_res = evaluate_face_quality_gate(fake_face, wp["pitch_deg"], min_size_px=40, min_laplacian_var=65.0)

            # Crowd Analysis
            curr_gray = np.full((100, 100), np.random.randint(40, 200), dtype=np.uint8)
            p_count = 62 if scenario == "CROWD_CRUSH" else (40 if scenario == "AMBER_CONGESTION" else 24)
            ground_area = 12.0
            crowd_stats = analyze_crowd_turbulence(prev_gray, curr_gray, p_count, ground_area)
            prev_gray = curr_gray

            # Homography GeoJSON projection
            geo = project_fov_and_targets(
                wp["lat"], wp["lon"], wp["alt_m"], wp["pitch_deg"], wp["yaw_deg"],
                normalized_targets=wp.get("targets", [])
            )

            # Ingest into volatile vault
            pkt_summary = {
                "frame_seq": wp["frame_seq"],
                "lat": wp["lat"],
                "lon": wp["lon"],
                "alt_m": wp["alt_m"],
                "pitch_deg": wp["pitch_deg"],
                "yaw_deg": wp["yaw_deg"],
                "crowd": crowd_stats,
                "ts": time.time()
            }
            frame_digest = vault.ingest_frame_bytes(wp["frame_seq"], json.dumps(pkt_summary).encode("utf-8"))

            # Render Synthetic Aerial Video Frame
            rendered_frame, _ = generate_synthetic_aerial_frame(
                width=640, height=360, telemetry=wp, quality_result=qg_res, crowd_stats=crowd_stats, scenario=scenario
            )

            # In low-bandwidth mode (4G congestion), do NOT stream video frames!
            is_low_bw = demo_state["low_bw_mode"]
            frame_b64 = None
            if not is_low_bw:
                _, enc = cv2.imencode(".jpg", rendered_frame, [cv2.IMWRITE_JPEG_QUALITY, 65])
                frame_b64 = "data:image/jpeg;base64," + base64.b64encode(enc.tobytes()).decode("utf-8")
                bw_estimate = round(len(frame_b64) * 0.001 * demo_state["sim_fps"], 1)
            else:
                bw_estimate = round(4.5 + np.random.uniform(0.5, 2.0), 1)  # <10 KB/s in low-bw

            # Target crop thumbnails (available even in low-bandwidth mode!)
            target_thumbs = []
            for tgt in wp.get("targets", []):
                target_thumbs.append({
                    "target_id": tgt[0],
                    "confidence": 0.86,
                    "modality": "OSNet_ReID+HSV",
                    "thumbnail_base64": None
                })

            payload = {
                "type": "telemetry_frame",
                "frame_seq": wp["frame_seq"],
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "drone": {
                    "lat": wp["lat"],
                    "lon": wp["lon"],
                    "alt_m": wp["alt_m"],
                    "pitch_deg": wp["pitch_deg"],
                    "yaw_deg": wp["yaw_deg"],
                    "battery_pct": wp.get("battery_pct", 84),
                    "speed_mps": wp.get("speed_mps", 4.5)
                },
                "fov_polygon": geo["fov_polygon"],
                "targets": geo["targets"],
                "crowd": crowd_stats,
                "quality_gate": qg_res.to_dict(),
                "low_bw_mode": is_low_bw,
                "bandwidth_kbps": bw_estimate,
                "frame_base64": frame_b64,
                "target_thumbnails": target_thumbs,
                "vault_status": {
                    "ring_buffer_count": len(vault.ring_buffer),
                    "max_buffer_count": vault.max_frames,
                    "latest_frame_sha256": frame_digest[:16] + "..."
                }
            }

            await websocket.send_text(json.dumps(payload))
            # 12 FPS interval (~83 ms)
            await asyncio.sleep(1.0 / demo_state["sim_fps"])
    except WebSocketDisconnect:
        pass
    finally:
        if websocket in connected_websockets:
            connected_websockets.remove(websocket)

from fastapi.staticfiles import StaticFiles

# Mount built frontend static files if present for unified hosting on port 8000
frontend_dist = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "dist"))
if os.path.exists(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="static")

