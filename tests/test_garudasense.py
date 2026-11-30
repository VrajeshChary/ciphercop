import os
import io
import json
import hashlib
import numpy as np
import cv2
import pytest
from fastapi.testclient import TestClient

from backend.homography_gis import project_fov_and_targets
from backend.edge_pipeline import (
    RealVideoCVPipeline,
    evaluate_face_quality_gate,
    analyze_crowd_turbulence,
    blur_non_target_bystanders,
    extract_appearance_profile,
    compare_appearance,
    render_crowd_flow_overlay,
    apply_vision_mode,
    compute_crush_countdown,
)
from backend.forensic_vault import BSA2023EvidenceVault
from backend.pdf_generator import generate_bsa63_pdf
from backend.app import app

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def _ensure_module_pipeline_ready():
    client.post("/api/v1/demo/reset")
    yield
    client.post("/api/v1/demo/reset")


def test_healthz_endpoint():
    response = client.get("/healthz")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "GarudaSense Command Gateway"
    assert "Bharatiya Sakshya Adhiniyam" in data["compliance"]
    assert "cv_detector_backend" in data

def test_auth_login():
    response = client.post("/api/v1/auth/login", json={"username": "operator", "password": "operator123"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "authenticated"
    assert data["user"]["role"] == "operator"
    assert "access_token" in data


def test_replay_missing_calibration_and_invalid_video():
    sources = client.get("/api/v1/media/sources").json()
    name = next(source["filename"] for source in sources if source["type"] == "preloaded")
    assert client.post("/api/v1/media/select", data={"filename": name}).status_code == 200
    invalid = client.post("/api/v1/media/upload", files={"file": ("broken.mp4", b"unreadable")})
    assert invalid.status_code in (415, 422)
    packet = client.get("/api/v1/telemetry/latest").json()
    assert packet["source_video"] == name
    assert packet["drone"] is None and packet["fov_polygon"] is None
    assert packet["crowd"]["density_ppm2"] is None
    assert packet["targets"] == [] and "bandwidth_kbps" not in packet
    assert packet["frame_base64"].startswith("data:image/jpeg;base64,")

def test_quality_gate_suppression_steep_pitch():
    # Steep pitch (e.g. -52.0° > 45.0°) must suppress FRT honestly
    real_crop = np.full((80, 80, 3), 150, dtype=np.uint8)
    res = evaluate_face_quality_gate(real_crop, pitch_deg=-52.0)
    assert res.crop_quality_passed is False
    assert "Steep aerial pitch" in res.reason
    assert "52.0° > 45.0°" in res.reason
    assert res.active_modality == "Person detection"

def test_quality_gate_suppression_small_crop():
    # Crop < 40px quality threshold must suppress FRT
    small_crop = np.full((32, 32, 3), 150, dtype=np.uint8)
    res = evaluate_face_quality_gate(small_crop, pitch_deg=-30.0, min_size_px=40)
    assert res.crop_quality_passed is False
    assert "quality threshold" in res.reason
    assert res.crop_w == 32
    assert res.crop_h == 32
    assert res.active_modality == "Person detection"

def test_quality_gate_suppression_motion_blur():
    # Blurry / smooth crop with low Laplacian variance (< 65.0) must suppress FRT
    blurry_crop = np.full((64, 64, 3), 120, dtype=np.uint8)
    res = evaluate_face_quality_gate(blurry_crop, pitch_deg=-30.0, min_laplacian_var=65.0)
    assert res.crop_quality_passed is False
    assert "Motion blur detected" in res.reason
    assert res.blur_score < 65.0
    assert res.active_modality == "Person detection"

def test_quality_gate_pass():
    # High-gradient textured face crop with pitch <= 45° and min(w,h) >= 40 passes
    checker = np.zeros((80, 80, 3), dtype=np.uint8)
    checker[::2, ::2] = 255
    checker[1::2, 1::2] = 255
    res = evaluate_face_quality_gate(checker, pitch_deg=-32.0, min_size_px=40, min_laplacian_var=65.0)
    assert res.crop_quality_passed is True
    assert "Quality Gate Passed" in res.reason
    assert res.active_modality == "Person detection"
    assert res.blur_score >= 65.0

def test_quality_gate_no_crop():
    # When no crop is available, quality gate reports honestly
    res = evaluate_face_quality_gate(None, pitch_deg=-30.0)
    assert res.crop_quality_passed is False
    assert "No pedestrian crop detected" in res.reason

def test_homography_gis_projection():
    geo = project_fov_and_targets(
        drone_lat=17.4239,
        drone_lon=78.4738,
        alt_m=52.0,
        pitch_deg=-34.0,
        yaw_deg=135.0,
        normalized_targets=[["TRK-01", 0.48, 0.55], ["TRK-02", 0.62, 0.41]]
    )
    assert "fov_polygon" in geo
    assert geo["fov_polygon"]["geometry"]["type"] == "Polygon"
    ring = geo["fov_polygon"]["geometry"]["coordinates"][0]
    assert len(ring) == 5
    assert ring[0] == ring[-1]  # Closed polygon ring
    assert len(geo["targets"]) == 2
    assert geo["targets"][0]["geometry"]["type"] == "Point"
    assert len(geo["targets"][0]["geometry"]["coordinates"]) == 2
    assert geo["ground_area_m2"] > 10.0

def test_crowd_turbulence_analysis():
    # Real Farneback optical flow on consecutive genuine NumPy frames
    prev = np.zeros((120, 160), dtype=np.uint8)
    curr = np.zeros((120, 160), dtype=np.uint8)
    cv2.circle(curr, (80, 60), 30, 255, -1)
    res = analyze_crowd_turbulence(prev, curr, person_count=50, ground_area_m2=10.0)
    assert "density_ppm2" in res
    assert res["density_ppm2"] == 5.0
    assert res["alert_level"] == "RED_CRUSH_WARNING"

def test_privacy_bystander_blurring():
    frame = np.full((100, 100, 3), 128, dtype=np.uint8)
    cv2.putText(frame, "CIVILIAN_FACE", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    bboxes = [
        (10, 10, 50, 50, False),  # Non-target bystander -> blurred
        (60, 60, 90, 90, True)    # Watchlist suspect -> preserved
    ]
    blurred = blur_non_target_bystanders(frame, bboxes)
    assert blurred.shape == frame.shape
    # Non-target region pixels modified by Gaussian blur
    assert not np.array_equal(blurred[10:30, 10:30], frame[10:30, 10:30])

def test_forensic_vault_merkle_and_real_tamper_detection(tmp_path):
    vault_inst = BSA2023EvidenceVault(device_serial_mac="TEST-UAV-01", storage_dir=str(tmp_path))
    # Ingest 10 real binary frame payloads
    raw_frames = [f"REAL_CAMERA_FRAME_DATA_SEQ_{i:04d}".encode("utf-8") for i in range(10)]
    for idx, fbytes in enumerate(raw_frames):
        vault_inst.ingest_frame_bytes(idx, fbytes)

    cert = vault_inst.seal_incident("EV-REAL-001", "M-HYD-01", "SI-HYD-409")
    assert cert["evidence_id"] == "EV-REAL-001"
    assert "raw_file_sha256" in cert
    assert len(cert["raw_file_sha256"]) == 64
    assert len(cert["merkle_root_sha256"]) == 64

    # 1. Verify original intact file on disk
    ok_res = vault_inst.verify_file_on_disk("EV-REAL-001")
    assert ok_res["status"] == "VERIFIED_INTACT"
    assert ok_res["match"] is True
    assert ok_res["expected_sha256"] == cert["raw_file_sha256"]

    # 2. Verify with actual tampered bytes (flip 1 byte in memory/disk)
    original_bytes = b"".join(raw_frames)
    tampered_bytes = bytearray(original_bytes)
    tampered_bytes[12] ^= 0xFF  # Corrupt byte 12

    tamper_res = vault_inst.verify_candidate_bytes("EV-REAL-001", bytes(tampered_bytes))
    assert tamper_res["status"] == "TAMPERING_DETECTED"
    assert tamper_res["match"] is False
    assert tamper_res["expected_sha256"] != tamper_res["computed_sha256"]
    assert "tamper_details" in tamper_res
    assert tamper_res["tamper_details"]["first_altered_byte_offset"] == 12

def test_bsa63_pdf_generation(tmp_path):
    cert = {
        "statute": "Bharatiya Sakshya Adhiniyam (BSA), 2023 — Section 63(4)",
        "evidence_id": "EV-TEST-PDF-01",
        "mission_id": "M-HYD-2026-01",
        "device_identifier": "TEST-UAV-MAC",
        "frame_range": [101, 150],
        "total_frames_sealed": 50,
        "buffer_duration_seconds": 3.33,
        "raw_file_sha256": "f" * 64,
        "raw_file_size_bytes": 1024,
        "merkle_root_sha256": "a" * 64,
        "chained_ledger_sha256": "b" * 64,
        "previous_ledger_sha256": "0" * 64,
        "sealed_utc": "2026-11-19T12:00:00Z",
        "storage_files": {"original_file": "EV-TEST-PDF-01_original.bin"}
    }
    pdf_path = str(tmp_path / "test_bsa63.pdf")
    out = generate_bsa63_pdf(cert, pdf_path)
    assert os.path.exists(out)
    assert os.path.getsize(out) > 1000
    with open(out, "rb") as f:
        assert f.read(4) == b"%PDF"

def test_real_file_upload_tamper_verification_api(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.app.vault", BSA2023EvidenceVault(storage_dir=str(tmp_path)))
    # Ingest telemetry to ensure buffer is populated
    for seq in range(10):
        client.post("/api/v1/telemetry", json={
            "mission_id": "M-HYD-2026-01",
            "frame_seq": 300 + seq,
            "lat": 17.4239,
            "lon": 78.4738,
            "alt_m": 50.0,
            "pitch_deg": -35.0,
            "yaw_deg": 135.0,
            "targets": []
        })

    # Sealing requires an actual decoded frame.
    assert client.get("/api/v1/telemetry/latest").status_code == 200
    ev_id = "EV-API-VERIFY-01"
    seal_r = client.post(f"/api/v1/evidence/seal/M-HYD-2026-01/{ev_id}")
    assert seal_r.status_code == 200
    cert = seal_r.json()

    # 1. Verify original stored file via API
    v_orig = client.post(f"/api/v1/evidence/{ev_id}/verify-original")
    assert v_orig.status_code == 200
    assert v_orig.json()["status"] == "VERIFIED_INTACT"
    assert v_orig.json()["match"] is True

    # 2. Upload an altered file to prove real tamper detection
    fake_file_content = b"THIS_IS_AN_UNAUTHORIZED_ALTERED_BITSTREAM"
    v_tampered = client.post(
        "/api/v1/evidence/verify",
        data={"evidence_id": ev_id},
        files={"file": ("tampered_evidence.bin", io.BytesIO(fake_file_content), "application/octet-stream")}
    )
    assert v_tampered.status_code == 200
    t_data = v_tampered.json()
    assert t_data["status"] == "TAMPERING_DETECTED"
    assert t_data["match"] is False
    assert t_data["computed_sha256"] == hashlib.sha256(fake_file_content).hexdigest()

def test_cv_pipeline_real_frame_detection(tmp_path):
    # Create a real MP4 video on the fly
    test_video_path = str(tmp_path / "test_feed.mp4")
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(test_video_path, fourcc, 15.0, (320, 240))
    for i in range(10):
        frame = np.full((240, 320, 3), 100 + i * 5, dtype=np.uint8)
        # Draw a simulated shape
        cv2.rectangle(frame, (100, 50), (160, 200), (40, 60, 180), -1)
        out.write(frame)
    out.release()

    pipeline = RealVideoCVPipeline(test_video_path)
    assert pipeline.total_frames >= 10
    telemetry = {"pitch_deg": -32.0, "alt_m": 50.0, "frame_seq": 101}
    watchlist = {"TRK-01": {"color_profile": {"hue_mean": 100, "sat_mean": 150, "val_mean": 120}}}
    annotated, targets, crowd, qg = pipeline.process_next_frame(telemetry, watchlist)

    assert annotated.shape == (240, 320, 3)
    assert "density_ppm2" in crowd
    assert "flow_angular_turbulence" in crowd
    assert qg.blur_score is None or qg.blur_score >= 0.0
    assert targets == []
    assert crowd["density_ppm2"] is None
    assert crowd["flow_angular_turbulence"] is None
    assert qg.to_dict()["allow_frt"] is False
    with pytest.raises(ValueError, match="could not be decoded"):
        pipeline.open_video(str(tmp_path / "missing.mp4"))
    assert pipeline.process_next_frame(telemetry, watchlist)[2]["source_frame"] == 2


def test_detector_failure_and_matched_color_never_generate_identities(tmp_path, monkeypatch):
    path = str(tmp_path / "fixture.avi")
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 5, (80, 80))
    frame = np.zeros((80, 80, 3), dtype=np.uint8)
    frame[::2] = 255
    writer.write(frame)
    writer.release()
    pipeline = RealVideoCVPipeline(path, weights_path=str(tmp_path / "absent.pt"))
    def known_box(image, **_options):
        return [{"cls_id": 0, "bbox": (10, 10, 70, 75), "crop": image[10:75, 10:70]}]
    monkeypatch.setattr(pipeline, "detect_pedestrians", known_box)
    watchlist = {"TRK-01": {"color_profile": {"hue_mean": 0, "sat_mean": 0, "val_mean": 127}}}
    annotated, targets, metrics, quality = pipeline.process_next_frame({}, watchlist)
    assert targets == []
    assert metrics["person_count"] == 1
    assert metrics["density_ppm2"] is None
    assert quality.to_dict()["allow_frt"] is False
    assert annotated[13:26, 18:45].std() < 20  # Detection stays blurred.
    pipeline.close()
    with pytest.raises(RuntimeError, match="No readable video"):
        pipeline.process_next_frame({}, watchlist)


def test_watchlist_hsv_appearance_matching_and_quality_gate(tmp_path):
    # Create a distinct red-upper / blue-lower person crop
    target_crop = np.zeros((80, 40, 3), dtype=np.uint8)
    target_crop[:40, :] = (20, 20, 220)   # Red in BGR
    target_crop[40:, :] = (220, 30, 20)   # Blue in BGR

    # Contrasting green/yellow crop
    other_crop = np.zeros((80, 40, 3), dtype=np.uint8)
    other_crop[:40, :] = (20, 200, 30)    # Green
    other_crop[40:, :] = (20, 220, 220)   # Yellow

    img_profile = extract_appearance_profile(target_crop)
    text_profile = extract_appearance_profile(None, upper_color="Red", lower_color="Blue")
    assert img_profile["source"] == "image_crop"
    assert text_profile["source"] == "color_descriptor"
    assert len(img_profile["feature_vector"]) == 256

    sim_same = compare_appearance(target_crop, img_profile)
    sim_diff = compare_appearance(other_crop, img_profile)
    assert sim_same >= 0.90
    assert sim_diff < 0.40
    assert compare_appearance(target_crop, text_profile) > compare_appearance(other_crop, text_profile)

    # Register via API with real PNG upload and verify pipeline tracks + gates per ID
    ok, encoded = cv2.imencode(".png", target_crop)
    assert ok
    resp = client.post(
        "/api/v1/missions/M-TEST-WL/watchlist",
        data={"target_id": "WL-01", "target_name": "Suspect Alpha", "upper_color": "Red", "lower_color": "Blue"},
        files={"file": ("suspect.png", encoded.tobytes(), "image/png")},
    )
    assert resp.status_code == 200
    target_record = resp.json()["target"]
    assert target_record["appearance_profile"]["source"] == "image_crop"

    video_path = str(tmp_path / "wl_test.avi")
    writer = cv2.VideoWriter(video_path, cv2.VideoWriter_fourcc(*"MJPG"), 10, (160, 160))
    frame = np.full((160, 160, 3), 60, dtype=np.uint8)
    frame[40:120, 60:100] = target_crop
    for _ in range(3):
        writer.write(frame)
    writer.release()

    pipeline = RealVideoCVPipeline(video_path, weights_path=str(tmp_path / "absent.pt"))
    pipeline.detect_pedestrians = lambda img, **options: [{
        "cls_id": 0, "cls_name": "person", "conf": 0.91,
        "bbox": (60, 40, 100, 120), "w": 40, "h": 80,
        "laplacian_var": 85.0, "norm_center": (0.5, 0.75),
        "crop": img[40:120, 60:100],
    }]
    _, tracked, _, _ = pipeline.process_next_frame(
        {"pitch_deg": -55.0},
        {"WL-01": target_record},
        privacy_blur=True,
        show_flow_overlay=False,
    )
    pipeline.close()
    assert len(tracked) == 1
    assert tracked[0]["track_id"].startswith("TRK-")
    assert tracked[0]["is_watchlist_match"] is True
    assert tracked[0]["similarity"] >= 0.72
    assert tracked[0]["quality_gate"]["face_px"] == 40
    assert tracked[0]["quality_gate"]["frt_allowed"] is False
    assert tracked[0]["quality_gate"]["active_modality"] == "Person detection"


def test_crowd_flow_overlay_rendering(tmp_path):
    frame = np.full((480, 640, 3), 40, dtype=np.uint8)
    before = frame.copy()
    flow = np.zeros((180, 320, 2), dtype=np.float32)
    # Create opposing flow in top-left quadrant to trigger turbulence
    flow[:90, :80, 0] = 3.0
    flow[:90, 80:160, 0] = -3.0
    flow[90:, :160, 1] = 2.5
    rendered = render_crowd_flow_overlay(
        frame, flow, [(40, 40, 80, 100), (120, 60, 160, 120)], density_ppm2=4.8, angular_std=1.6
    )
    assert rendered.shape == before.shape
    assert not np.array_equal(rendered, before)

    video_path = str(tmp_path / "flow_test.avi")
    writer = cv2.VideoWriter(video_path, cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 240))
    for i in range(4):
        f = np.zeros((240, 320, 3), dtype=np.uint8)
        cv2.rectangle(f, (40 + i * 10, 60), (90 + i * 10, 160), (200, 200, 200), -1)
        writer.write(f)
    writer.release()
    pipeline = RealVideoCVPipeline(video_path, weights_path=str(tmp_path / "absent.pt"))
    pipeline.detect_pedestrians = lambda img, **options: []
    pipeline.process_next_frame({}, {}, show_flow_overlay=True)
    out_frame, _, crowd, _ = pipeline.process_next_frame({}, {}, show_flow_overlay=True)
    pipeline.close()
    assert out_frame.shape == (240, 320, 3)
    assert crowd["flow_angular_turbulence"] is not None


def test_evidence_seal_download_clip_and_multipart_tamper_audit(tmp_path, monkeypatch):
    from backend import app as gateway

    isolated_vault = BSA2023EvidenceVault(storage_dir=str(tmp_path))
    monkeypatch.setattr(gateway, "vault", isolated_vault)
    isolated_vault.ingest_frame_bytes(1, b"SEALED_FRAME_0001_PAYLOAD")
    isolated_vault.ingest_frame_bytes(2, b"SEALED_FRAME_0002_PAYLOAD")

    login_res = client.post("/api/v1/auth/login", json={"username": "operator", "password": "operator123"})
    token = login_res.json()["access_token"]

    ev_id = "EV-CLIP-AUDIT-01"
    seal_res = client.post(
        f"/api/v1/evidence/seal/M-HYD-2026-01/{ev_id}",
        data={"notes": "Disk-backed audit test"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert seal_res.status_code == 200
    cert = seal_res.json()
    assert cert["clip_download_url"] == f"/api/v1/evidence/{ev_id}/download_clip"
    assert (tmp_path / f"{ev_id}_BSA63.pdf").is_file()

    clip_res = client.get(cert["clip_download_url"])
    assert clip_res.status_code == 200
    clip_bytes = clip_res.content
    assert hashlib.sha256(clip_bytes).hexdigest() == cert["raw_file_sha256"]

    # Intact multipart upload
    ok_verify = client.post(
        "/api/v1/evidence/verify",
        data={"evidence_id": ev_id},
        files={"file": ("sealed_clip.bin", clip_bytes, "application/octet-stream")},
    )
    assert ok_verify.status_code == 200
    ok_data = ok_verify.json()
    assert ok_data["status"] == "VERIFIED_INTACT"
    assert len(ok_data["computed_sha256"]) == 64
    assert ok_data["computed_sha256"] == ok_data["expected_sha256"]

    # 1-byte modified multipart upload
    tampered = bytearray(clip_bytes)
    tampered[0] ^= 0x01
    bad_verify = client.post(
        "/api/v1/evidence/verify",
        data={"evidence_id": ev_id},
        files={"file": ("tampered_clip.bin", bytes(tampered), "application/octet-stream")},
    )
    assert bad_verify.status_code == 200
    bad_data = bad_verify.json()
    assert bad_data["status"] == "TAMPERING_DETECTED"
    assert len(bad_data["computed_sha256"]) == 64
    assert bad_data["computed_sha256"] != bad_data["expected_sha256"]


def test_cap_v12_dispatch_and_unconfirmed_guard():
    import xml.etree.ElementTree as ET
    from backend import app as gateway

    mission_id = "M-HYD-2026-01"
    alert_id = "ALRT-CAP-TEST-01"
    gateway.hitl_alerts[mission_id] = [{
        "alert_id": alert_id,
        "mission_id": mission_id,
        "target_id": "TRK-001",
        "type": "GEOFENCE_INTRUSION",
        "title": "Restricted Zone Intrusion (TRK-001)",
        "modality": "Geofence Perimeter (Point-in-Polygon)",
        "confidence": 0.88,
        "status": "PENDING_CONFIRMATION",
        "timestamp_utc": "2026-11-29T00:00:00+00:00",
        "location": "VIP / Barricade Zone",
    }]

    # Unconfirmed alert must be rejected with HTTP 409
    unconfirmed_res = client.post(f"/api/v1/alerts/{alert_id}/dispatch_cap")
    assert unconfirmed_res.status_code == 409

    # Invalid HITL action must be rejected with HTTP 422 VALIDATION_ERROR
    bad_action = client.post(
        f"/api/v1/missions/{mission_id}/alerts/{alert_id}/action",
        json={"action": "IGNORE", "officer_notes": "invalid"},
    )
    assert bad_action.status_code == 422
    assert bad_action.json()["error"] == "VALIDATION_ERROR"

    # Confirm via HITL officer action
    login_res = client.post("/api/v1/auth/login", json={"username": "operator", "password": "operator123"})
    token = login_res.json()["access_token"]
    confirm_res = client.post(
        f"/api/v1/missions/{mission_id}/alerts/{alert_id}/action",
        json={"action": "CONFIRM", "officer_notes": "Dispatch patrol unit"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert confirm_res.status_code == 200
    assert confirm_res.json()["alert"]["status"] == "OFFICER_CONFIRMED"

    # Dispatch CAP v1.2
    cap_res = client.post(f"/api/v1/alerts/{alert_id}/dispatch_cap")
    assert cap_res.status_code == 200
    data = cap_res.json()
    cap = data["cap_json"]
    assert cap["sender"] == "TGICCC-GARUDASENSE-DFR"
    assert cap["status"] == "Actual"
    assert cap["msgType"] == "Alert"
    assert cap["info"]["urgency"] == "Immediate"
    assert cap["info"]["certainty"] == "Observed"
    param_names = {p["valueName"] for p in cap["info"]["parameter"]}
    assert {"density_ppm2", "active_modality", "bsa63_merkle_sha256"} <= param_names
    assert "circle" in cap["info"]["area"] and "polygon" in cap["info"]["area"]

    root = ET.fromstring(data["cap_xml"])
    assert root.tag.endswith("alert")

    xml_res = client.get(data["xml_download_url"])
    assert xml_res.status_code == 200
    assert "application/xml" in xml_res.headers["content-type"]
    assert "TGICCC-GARUDASENSE-DFR" in xml_res.text


def test_default_trails_follow_boxes_when_detection_order_changes(tmp_path):
    video_path = str(tmp_path / "tracking.avi")
    writer = cv2.VideoWriter(video_path, cv2.VideoWriter_fourcc(*"MJPG"), 10, (200, 200))
    for _ in range(3):
        writer.write(np.zeros((200, 200, 3), dtype=np.uint8))
    writer.release()
    pipeline = RealVideoCVPipeline(video_path, weights_path=str(tmp_path / "absent.pt"))
    boxes_by_frame = iter([
        [(10, 20, 30, 60), (150, 20, 170, 60)],
        [(151, 20, 171, 60), (11, 20, 31, 60)],
        [(12, 20, 32, 60)],
    ])

    def detections(frame, **options):
        return [
            {"cls_id": 0, "conf": .9, "bbox": (x1, y1, x2, y2),
             "w": x2 - x1, "h": y2 - y1, "laplacian_var": None,
             "crop": frame[y1:y2, x1:x2]}
            for x1, y1, x2, y2 in next(boxes_by_frame)
        ]

    pipeline.detect_pedestrians = detections
    try:
        pipeline.process_next_frame({}, {})
        pipeline.process_next_frame({}, {})
        assert [point[0] for point, _ in pipeline._trails["TRK-001"]] == [20, 21]
        assert [point[0] for point, _ in pipeline._trails["TRK-002"]] == [160, 161]
        pipeline.process_next_frame({}, {})
        assert set(pipeline._trails) == {"TRK-001"}
    finally:
        pipeline.close()


def test_geofence_breach_dwell_and_trajectory_trails(tmp_path):
    import time
    video_path = str(tmp_path / "geofence_test.avi")
    writer = cv2.VideoWriter(video_path, cv2.VideoWriter_fourcc(*"MJPG"), 10, (200, 200))
    for _ in range(3):
        writer.write(np.full((200, 200, 3), 50, dtype=np.uint8))
    writer.release()

    pipeline = RealVideoCVPipeline(video_path, weights_path=str(tmp_path / "absent.pt"))
    # Bottom-center footpoint (145, 160) lies inside default RESTRICTED_ZONE_NORM (0.55..0.92, 0.45..0.90)
    pipeline.detect_pedestrians = lambda img, **options: [{
        "cls_id": 0, "cls_name": "person", "conf": 0.90,
        "bbox": (130, 100, 160, 160), "w": 30, "h": 60,
        "laplacian_var": 75.0, "norm_center": (0.725, 0.80),
        "crop": img[100:160, 130:160],
    }]

    _, tracked_1, crowd_1, _ = pipeline.process_next_frame({}, {}, geofence_enabled=True, show_flow_overlay=False)
    assert len(tracked_1) == 1
    tid = tracked_1[0]["track_id"]
    assert tracked_1[0]["in_restricted_zone"] is True
    assert tracked_1[0]["geofence_breach"] is False
    assert crowd_1["geofence_breaches"] == 0

    # Simulate > 2.0s dwell inside restricted zone
    pipeline._zone_entry_time[tid] = time.monotonic() - 2.5
    _, tracked_2, crowd_2, _ = pipeline.process_next_frame({}, {}, geofence_enabled=True, show_flow_overlay=False)
    pipeline.close()
    assert tracked_2[0]["geofence_breach"] is True
    assert tracked_2[0]["dwell_seconds"] > 2.0
    assert crowd_2["geofence_breaches"] == 1
    assert len(pipeline._trails[tid]) == 2


def test_cross_drone_reid_handover_and_demo_reset():
    # Ensure baseline video is active
    sources = client.get("/api/v1/media/sources").json()
    target_vid = next(
        (s["filename"] for s in sources if "uav0000339" in s["filename"]),
        sources[0]["filename"],
    )

    ho_res = client.post(
        "/api/v1/missions/M-HYD-2026-01/handover",
        json={
            "from_drone_id": "UAV-01",
            "to_drone_id": "UAV-02",
            "target_video": target_vid,
            "track_id": "TRK-001",
        },
    )
    assert ho_res.status_code == 200
    ho_data = ho_res.json()
    assert ho_data["status"] == "handed_over"
    assert ho_data["handover_target"]["target_id"] == "HANDOVER-UAV-02-TRK-001"
    assert ho_data["event"]["type"] == "DRONE_HANDOVER"

    wl = client.get("/api/v1/missions/M-HYD-2026-01/watchlist").json()
    assert any(t["target_id"] == "HANDOVER-UAV-02-TRK-001" for t in wl)
    alerts = client.get("/api/v1/missions/M-HYD-2026-01/alerts").json()
    assert any(a["type"] == "DRONE_HANDOVER" for a in alerts)

    pkt = client.get("/api/v1/telemetry/latest").json()
    assert pkt["drone"] is not None
    assert pkt["drone"]["drone_id"] == "UAV-02"
    assert pkt["fov_polygon"] is not None

    # 1-Click Jury Reset restores clean state
    reset_res = client.post("/api/v1/demo/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["status"] == "reset"
    assert client.get("/api/v1/missions/M-HYD-2026-01/alerts").json() == []
    assert client.get("/api/v1/missions/M-HYD-2026-01/watchlist").json() == []
    pkt_after = client.get("/api/v1/telemetry/latest").json()
    assert pkt_after["drone"] is None


def test_cap_v12_nearest_unit_haversine_assignment():
    from backend import app as gateway

    mission_id = "M-HYD-2026-01"
    alert_id = "ALRT-FRV-TEST-01"
    gateway.hitl_alerts[mission_id] = [{
        "alert_id": alert_id,
        "mission_id": mission_id,
        "target_id": "TRK-002",
        "type": "RED_CRUSH_WARNING",
        "title": "Crowd Crush Risk",
        "modality": "Person detection",
        "confidence": 0.92,
        "status": "OFFICER_CONFIRMED",
        "timestamp_utc": "2026-11-29T00:00:00+00:00",
        "location": "Tank Bund Sector",
    }]

    res = client.post(f"/api/v1/alerts/{alert_id}/dispatch_cap")
    assert res.status_code == 200
    data = res.json()
    assert data["assigned_unit"] in {"FRV-HYD-112-04", "2W-BLUECOLT-19", "2W-BLUECOLT-27"}
    assert data["distance_m"] > 0
    assert data["eta_sec"] > 0
    param_map = {p["valueName"]: p["value"] for p in data["cap_json"]["info"]["parameter"]}
    assert param_map["assigned_unit"] == data["assigned_unit"]
    assert float(param_map["distance_m"]) == data["distance_m"]
    assert float(param_map["eta_sec"]) == data["eta_sec"]
    assert data["assigned_unit"] in data["cap_xml"]
    client.post("/api/v1/demo/reset")


def test_vision_modes_clahe_thermal_and_mean_luma(tmp_path):
    dark = np.full((120, 160, 3), 25, dtype=np.uint8)
    cv2.rectangle(dark, (30, 30), (90, 90), (40, 50, 60), -1)

    clahe_img = apply_vision_mode(dark, "low_light_clahe")
    thermal_img = apply_vision_mode(dark, "thermal_lut")
    assert clahe_img.shape == dark.shape and not np.array_equal(clahe_img, dark)
    assert thermal_img.shape == dark.shape and not np.array_equal(thermal_img, dark)

    video_path = str(tmp_path / "dark_test.avi")
    writer = cv2.VideoWriter(video_path, cv2.VideoWriter_fourcc(*"MJPG"), 10, (160, 120))
    for _ in range(3):
        writer.write(dark)
    writer.release()

    pipeline = RealVideoCVPipeline(video_path, weights_path=str(tmp_path / "absent.pt"))
    pipeline.detect_pedestrians = lambda img, **options: []
    _, _, crowd, _ = pipeline.process_next_frame({}, {}, vision_mode="low_light_clahe", show_flow_overlay=False)
    pipeline.close()
    assert crowd["mean_luma"] < 75.0
    assert crowd["low_light"] is True
    assert crowd["vision_mode"] == "low_light_clahe"

    assert client.post("/api/v1/media/vision_mode", data={"vision_mode": "thermal_lut"}).status_code == 200
    assert client.post("/api/v1/media/vision_mode", data={"vision_mode": "invalid"}).status_code == 400
    client.post("/api/v1/media/vision_mode", data={"vision_mode": "rgb"})


def test_predictive_crush_countdown_calculation():
    # Density rising from 2.0 to 3.5 over 30 seconds => +3.0 p/m2/min => (4.5 - 3.5) / (3.0/60) = 20.0s
    series = [(float(i * 10), 2.0 + i * 0.5) for i in range(4)]
    rate, eta = compute_crush_countdown(series, current_density=3.5)
    assert rate == 3.0
    assert eta == 20.0

    # Flat density => no crush ETA
    flat_rate, flat_eta = compute_crush_countdown([(0.0, 2.0), (10.0, 2.0)], current_density=2.0)
    assert flat_rate == 0.0
    assert flat_eta is None


def test_mission_aar_pdf_endpoint(tmp_path, monkeypatch):
    from backend import app as gateway

    isolated_vault = BSA2023EvidenceVault(storage_dir=str(tmp_path))
    monkeypatch.setattr(gateway, "vault", isolated_vault)
    isolated_vault.ingest_frame_bytes(1, b"AAR_TEST_FRAME")
    isolated_vault.seal_incident("EV-AAR-01", "M-HYD-2026-01", "operator")

    gateway.hitl_alerts["M-HYD-2026-01"] = [{
        "alert_id": "ALRT-AAR-01",
        "mission_id": "M-HYD-2026-01",
        "target_id": "TRK-001",
        "type": "GEOFENCE_INTRUSION",
        "title": "VIP Zone Intrusion",
        "modality": "Geofence Perimeter",
        "confidence": 0.9,
        "status": "OFFICER_CONFIRMED",
        "timestamp_utc": "2026-11-29T00:00:00+00:00",
        "location": "Tank Bund",
    }]

    res = client.get("/api/v1/missions/M-HYD-2026-01/aar.pdf")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content.startswith(b"%PDF")
    client.post("/api/v1/demo/reset")


def test_gps_spoof_kinematic_guard():
    client.post("/api/v1/demo/reset")
    first = client.post("/api/v1/telemetry", json={
        "mission_id": "M-HYD-2026-01",
        "frame_seq": 1,
        "lat": 17.4239,
        "lon": 78.4738,
        "alt_m": 50.0,
        "pitch_deg": -35.0,
        "yaw_deg": 90.0,
        "timestamp": 1000.0,
    })
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["status"] == "ingested"
    assert first_data["telemetry_status"] == "NOMINAL"
    held_polygon = first_data["geospatial"]["fov_polygon"]

    # Spoofed ~1.1km horizontal jump in 1 second (> 45 m/s)
    spoof = client.post("/api/v1/telemetry", json={
        "mission_id": "M-HYD-2026-01",
        "frame_seq": 2,
        "lat": 17.4339,
        "lon": 78.4738,
        "alt_m": 50.0,
        "pitch_deg": -35.0,
        "yaw_deg": 90.0,
        "timestamp": 1001.0,
    })
    assert spoof.status_code == 200
    spoof_data = spoof.json()
    assert spoof_data["status"] == "GPS_ANOMALY_HOLD"
    assert spoof_data["warning"] == "GPS_SPOOF_WARNING"
    assert spoof_data["implied_speed_mps"] > 45.0
    assert spoof_data["geospatial"]["fov_polygon"] == held_polygon

    latest = client.get("/api/v1/telemetry/latest").json()
    assert latest["telemetry_status"] == "GPS_ANOMALY_HOLD"
    assert latest["gps_spoof_warning"]["warning"] == "GPS_SPOOF_WARNING"
    client.post("/api/v1/demo/reset")


def test_alert_deduplication_10s_window():
    from backend.state import record_deduplicated_alert
    from backend import app as gateway

    mission_id = "M-HYD-2026-01"
    gateway.hitl_alerts[mission_id] = []
    a1 = record_deduplicated_alert(mission_id, "GEOFENCE_INTRUSION", "TRK-009", {
        "alert_id": "ALRT-DEDUP-1",
        "mission_id": mission_id,
        "target_id": "TRK-009",
        "type": "GEOFENCE_INTRUSION",
        "title": "VIP Intrusion",
        "modality": "Geofence",
        "confidence": 0.75,
        "status": "PENDING_CONFIRMATION",
        "location": "VIP Zone",
    })
    a2 = record_deduplicated_alert(mission_id, "GEOFENCE_INTRUSION", "TRK-009", {
        "alert_id": "ALRT-DEDUP-2",
        "mission_id": mission_id,
        "target_id": "TRK-009",
        "type": "GEOFENCE_INTRUSION",
        "title": "VIP Intrusion",
        "modality": "Geofence",
        "confidence": 0.91,
        "status": "PENDING_CONFIRMATION",
        "location": "VIP Zone",
    })
    assert len(gateway.hitl_alerts[mission_id]) == 1
    assert a1 is a2
    assert a2["occurrence_count"] == 2
    assert a2["confidence"] == 0.91
    assert "last_seen_utc" in a2
    client.post("/api/v1/demo/reset")


def test_dpdp_purge_unsealed_preserves_sealed(tmp_path, monkeypatch):
    from backend import app as gateway
    from backend.db import GarudaSenseDB
    import backend.state as state_mod
    import backend.routers.missions as missions_mod

    isolated_db = GarudaSenseDB(db_path=str(tmp_path / "dpdp_test.db"))
    isolated_db.save_mission({"mission_id": "M-HYD-2026-01", "zone_name": "Test Zone", "status": "REPLAY"})
    monkeypatch.setattr(state_mod, "db", isolated_db)
    monkeypatch.setattr(missions_mod, "db", isolated_db)
    monkeypatch.setattr(gateway, "db", isolated_db)

    isolated_vault = BSA2023EvidenceVault(storage_dir=str(tmp_path / "vault"))
    monkeypatch.setattr(gateway, "vault", isolated_vault)
    isolated_vault.ingest_frame_bytes(1, b"SEALED_EVIDENCE_BYTES")
    cert = isolated_vault.seal_incident("EV-DPDP-01", "M-HYD-2026-01", "operator")
    bundle_path = isolated_vault.get_bundle_path("EV-DPDP-01")
    isolated_db.save_sealed_record(cert, file_path=bundle_path)

    # Add unsealed frames + unconfirmed and confirmed alerts
    isolated_vault.ingest_frame_bytes(2, b"UNSEALED_FRAME_A")
    isolated_vault.ingest_frame_bytes(3, b"UNSEALED_FRAME_B")
    unconfirmed = {"alert_id": "ALRT-UNCONF", "status": "PENDING_CONFIRMATION", "type": "GEOFENCE_INTRUSION"}
    confirmed = {"alert_id": "ALRT-CONF", "status": "OFFICER_CONFIRMED", "type": "RED_CRUSH_WARNING"}
    isolated_db.save_alert("M-HYD-2026-01", unconfirmed)
    isolated_db.save_alert("M-HYD-2026-01", confirmed)
    gateway.hitl_alerts["M-HYD-2026-01"] = [unconfirmed, confirmed]

    res = client.post("/api/v1/missions/M-HYD-2026-01/purge_unsealed")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "purged"
    assert data["purged_ring_buffer_frames"] == 3
    assert data["purged_unconfirmed_alerts"] == 1
    assert data["preserved_sealed_records"] == 1
    assert len(isolated_vault.ring_buffer) == 0
    assert [a["alert_id"] for a in gateway.hitl_alerts["M-HYD-2026-01"]] == ["ALRT-CONF"]
    assert [a["alert_id"] for a in isolated_db.load_hitl_alerts().get("M-HYD-2026-01", [])] == ["ALRT-CONF"]
    assert len(isolated_db.load_sealed_records()) == 1
    assert isolated_db.load_sealed_records()[0]["raw_file_sha256"] == cert["raw_file_sha256"]
    assert os.path.isfile(bundle_path)
    assert isolated_vault.verify_file_on_disk("EV-DPDP-01")["match"] is True
    client.post("/api/v1/demo/reset")


def test_sqlite_persistence_and_consistent_error_schema(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    import sqlite3
    from backend.db import GarudaSenseDB

    # 1. Consistent JSON error schema across routers
    err_404 = client.get("/api/v1/evidence/NON_EXISTENT_ID/pdf")
    assert err_404.status_code == 404
    body_404 = err_404.json()
    assert body_404["error"] == "HTTP_404"
    assert "detail" in body_404 and "timestamp_utc" in body_404

    err_401 = client.post("/api/v1/auth/login", json={"username": "operator", "password": "wrong"})
    assert err_401.status_code == 401
    assert err_401.json()["error"] == "HTTP_401"

    # 2. SQLite WAL mode, Foreign Key enforcement, Audit Log & Persistence survive reload
    db_file = str(tmp_path / "test_garudasense.db")
    db1 = GarudaSenseDB(db_path=db_file)
    health = db1.get_health_details()
    assert health["db_status"] == "ok"
    assert health["journal_mode"] == "wal"
    assert health["foreign_keys"] is True

    # Foreign key constraint rejects orphaned sealed_evidence without a parent mission
    with pytest.raises(sqlite3.IntegrityError):
        db1.save_sealed_record({
            "evidence_id": "EV-ORPHAN",
            "mission_id": "M-DOES-NOT-EXIST",
            "merkle_root_sha256": "b" * 64,
            "raw_file_sha256": "a" * 64,
            "sealed_utc": "2026-11-29T00:00:00+00:00",
        })

    db1.save_mission({"mission_id": "M-PERSIST-01", "zone_name": "Sector 4", "status": "ACTIVE", "created_at": "2026-11-29T00:00:00+00:00"})
    db1.save_alert("M-PERSIST-01", {"alert_id": "ALRT-DB-1", "status": "OFFICER_CONFIRMED"})
    db1.log_hitl_action(
        mission_id="M-PERSIST-01",
        alert_id="ALRT-DB-1",
        action="CONFIRM",
        status="OFFICER_CONFIRMED",
        officer_id="operator",
        officer_notes="Verified visually",
        action_timestamp="2026-11-29T00:05:00+00:00",
    )
    db1.save_sealed_record({
        "evidence_id": "EV-DB-1",
        "mission_id": "M-PERSIST-01",
        "merkle_root_sha256": "c" * 64,
        "raw_file_sha256": "a" * 64,
        "file_path": str(tmp_path / "EV-DB-1.bin"),
        "sealed_utc": "2026-11-29T00:06:00+00:00",
    })

    # Concurrent SQLite writes across threads must not hit 'database is locked'
    def concurrent_write(idx: int) -> None:
        db1.log_hitl_action(
            mission_id="M-PERSIST-01",
            alert_id=f"ALRT-CONC-{idx}",
            action="CONFIRM",
            status="OFFICER_CONFIRMED",
            officer_id="operator",
            officer_notes=f"Concurrent note {idx}",
            action_timestamp="2026-11-29T00:07:00+00:00",
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(concurrent_write, range(24)))

    db2 = GarudaSenseDB(db_path=db_file)
    assert "M-PERSIST-01" in db2.load_missions()
    assert db2.load_hitl_alerts()["M-PERSIST-01"][0]["alert_id"] == "ALRT-DB-1"
    sealed_rows = db2.load_sealed_records()
    assert sealed_rows[0]["evidence_id"] == "EV-DB-1"
    assert sealed_rows[0]["merkle_root_sha256"] == "c" * 64
    assert sealed_rows[0]["raw_file_sha256"] == "a" * 64
    assert len(db2.load_hitl_audit_log("M-PERSIST-01")) == 25
    h2 = db2.get_health_details()
    assert h2["db_status"] == "ok"
    assert h2["row_counts"]["missions"] == 1
    assert h2["row_counts"]["sealed_evidence"] == 1
    assert h2["row_counts"]["hitl_audit_log"] == 25


def test_vault_sqlite_persistence_across_reinitialization(tmp_path):
    from backend.db import GarudaSenseDB

    v1 = BSA2023EvidenceVault(storage_dir=str(tmp_path / "vault"))
    db1 = GarudaSenseDB(db_path=str(tmp_path / "persist.db"))
    db1.save_mission({"mission_id": "M-HYD-2026-01", "status": "REPLAY"})
    v1.ingest_frame_bytes(1, b"QA_FRAME_1")
    v1.ingest_frame_bytes(2, b"QA_FRAME_2")
    cert = v1.seal_incident("EV-QA-PERSIST-01", "M-HYD-2026-01", "forensic_auditor")
    bundle_path = v1.get_bundle_path("EV-QA-PERSIST-01")
    db1.save_sealed_record(cert, file_path=bundle_path)

    v2 = BSA2023EvidenceVault(storage_dir=str(tmp_path / "vault"))
    db2 = GarudaSenseDB(db_path=str(tmp_path / "persist.db"))
    with v2._connect_registry() as reg:
        assert reg.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert v2.get_sealed_certificate("EV-QA-PERSIST-01") == cert
    assert len(v2.get_all_sealed_evidence()) == 1
    assert v2.verify_file_on_disk("EV-QA-PERSIST-01")["status"] == "VERIFIED_INTACT"
    persisted = db2.load_sealed_records()
    assert len(persisted) == 1
    assert persisted[0]["merkle_root_sha256"] == cert["merkle_root_sha256"]
    assert persisted[0]["raw_file_sha256"] == cert["raw_file_sha256"]
    assert persisted[0]["file_path"] == bundle_path
    assert persisted[0]["sealed_utc"] == cert["sealed_utc"]


def test_invalid_and_malformed_inputs():
    # Bad/corrupt image bytes on watchlist upload must be rejected with 415
    wl_res = client.post(
        "/api/v1/missions/M-HYD-2026-01/watchlist",
        data={"target_id": "WL-BAD", "target_name": "Bad Upload", "upper_color": "Red", "lower_color": "Black"},
        files={"file": ("not_an_image.txt", b"corrupt_non_image_bytes", "text/plain")},
    )
    assert wl_res.status_code == 415
    assert wl_res.json()["error"] == "HTTP_415"

    # Out-of-range GPS coordinates -> 422 VALIDATION_ERROR
    bad_gps = client.post("/api/v1/telemetry", json={
        "mission_id": "M-HYD-2026-01", "frame_seq": 1,
        "lat": 120.0, "lon": 78.4, "alt_m": 50.0, "pitch_deg": -35.0, "yaw_deg": 0.0,
    })
    assert bad_gps.status_code == 422
    assert bad_gps.json()["error"] == "VALIDATION_ERROR"

    # Invalid vision mode -> 400
    bad_vm = client.post("/api/v1/media/vision_mode", data={"vision_mode": "xray"})
    assert bad_vm.status_code == 400
    assert bad_vm.json()["error"] == "HTTP_400"

    # Unknown evidence_id on verify, download_clip, download_pdf -> 404
    assert client.post(
        "/api/v1/evidence/verify",
        data={"evidence_id": "EV-DOES-NOT-EXIST"},
        files={"file": ("x.bin", b"123", "application/octet-stream")},
    ).status_code == 404
    assert client.get("/api/v1/evidence/EV-DOES-NOT-EXIST/download_clip").status_code == 404
    assert client.get("/api/v1/evidence/EV-DOES-NOT-EXIST/download_pdf").status_code == 404
    client.post("/api/v1/demo/reset")


def test_concurrent_websocket_clients():
    import time

    with client.websocket_connect("/ws/v1/missions/M-HYD-2026-01/live") as ws1, \
         client.websocket_connect("/ws/v1/missions/M-HYD-2026-01/live") as ws2, \
         client.websocket_connect("/ws/v1/missions/M-HYD-2026-01/live") as ws3:
        for ws in (ws1, ws2, ws3):
            pkt = ws.receive_json()
            assert pkt["mission_id"] == "M-HYD-2026-01"
            assert isinstance(pkt["frame_seq"], int)
            assert "crowd" in pkt
        assert client.get("/healthz").json()["active_ws_clients"] == 3

    for _ in range(25):
        if client.get("/healthz").json()["active_ws_clients"] == 0:
            break
        time.sleep(0.05)
    assert client.get("/healthz").json()["active_ws_clients"] == 0
    assert client.get("/api/v1/system/metrics").json()["active_ws_clients"] == 0


def test_healthz_and_system_metrics_observability():
    hz = client.get("/healthz")
    assert hz.status_code == 200
    hz_data = hz.json()
    assert hz_data["status"] == "ok"
    assert isinstance(hz_data["uptime_seconds"], (int, float))
    assert hz_data["uptime_seconds"] >= 0
    assert isinstance(hz_data["active_ws_clients"], int)
    assert hz_data["sqlite_status"] == "ok"
    assert hz_data["db_status"] == "ok"
    assert set(hz_data["db_row_counts"].keys()) >= {"missions", "sealed_evidence", "hitl_audit_log", "hitl_alerts"}

    m = client.get("/api/v1/system/metrics")
    assert m.status_code == 200
    m_data = m.json()
    assert isinstance(m_data["uptime_seconds"], (int, float))
    assert isinstance(m_data["active_ws_clients"], int)
    assert isinstance(m_data["pipeline_fps"], (int, float))
    assert isinstance(m_data["ram_buffer_frames"], int)
    assert m_data["ram_buffer_capacity"] == 450
    assert isinstance(m_data["ram_buffer_utilization_pct"], (int, float))
    assert isinstance(m_data["evidence_storage_bytes"], int)
    assert m_data["sqlite_status"] == "ok"
    assert m_data["db_status"] == "ok"
    assert set(m_data["db_row_counts"].keys()) >= {"missions", "sealed_evidence", "hitl_audit_log", "hitl_alerts"}

    # Trigger an audited login and confirm rotating log file exists
    login_resp = client.post("/api/v1/auth/login", json={"username": "operator", "password": "operator123"})
    assert login_resp.status_code == 200
    assert login_resp.json().get("access_token")
    from backend.state import LOGS_DIR

    log_path = os.path.join(LOGS_DIR, "garudasense.log")
    assert os.path.exists(log_path)
    assert os.path.getsize(log_path) > 0


def test_security_path_traversal_and_id_sanitization():
    for bad_id in ("..%2Fetc%2Fpasswd", ".._.._passwd", "a", "bad$id!"):
        if bad_id == ".._.._passwd":
            # '.._.._passwd' matches allowlist? Wait: '.' is NOT in [A-Za-z0-9_-], so it is rejected.
            pass
        r1 = client.get(f"/api/v1/evidence/{bad_id}/download_pdf")
        assert r1.status_code in (400, 404)
        r2 = client.get(f"/api/v1/missions/{bad_id}/alerts")
        assert r2.status_code in (400, 404)
    # Explicit form parameter path-traversal check
    r_verify = client.post(
        "/api/v1/evidence/verify",
        data={"evidence_id": "../etc/passwd"},
        files={"file": ("x.bin", b"123", "application/octet-stream")},
    )
    assert r_verify.status_code == 400
    assert r_verify.json()["error"] == "HTTP_400"


def test_security_magic_bytes_and_oversized_upload_rejection():
    # 1. Invalid magic bytes on watchlist image -> 415
    bad_img = client.post(
        "/api/v1/missions/M-HYD-2026-01/watchlist",
        data={"target_id": "WL-SEC-1", "target_name": "Bad Magic"},
        files={"file": ("fake.jpg", b"NOT_A_JPEG_FILE", "image/jpeg")},
    )
    assert bad_img.status_code == 415
    assert bad_img.json()["error"] == "HTTP_415"

    # 2. Oversized (> 10 MB) watchlist image -> 413
    oversized_jpeg = b"\xff\xd8\xff\xe0" + (b"\x00" * (10 * 1024 * 1024 + 128))
    big_img = client.post(
        "/api/v1/missions/M-HYD-2026-01/watchlist",
        data={"target_id": "WL-SEC-2", "target_name": "Too Big"},
        files={"file": ("huge.jpg", oversized_jpeg, "image/jpeg")},
    )
    assert big_img.status_code == 413
    assert big_img.json()["error"] == "HTTP_413"

    # 3. Invalid magic bytes on video upload -> 415
    bad_vid = client.post(
        "/api/v1/media/upload",
        files={"file": ("spoofed.mp4", b"<html>not a video</html>", "video/mp4")},
    )
    assert bad_vid.status_code == 415
    assert bad_vid.json()["error"] == "HTTP_415"


def test_security_unauthorized_token_and_rate_limiting():
    from backend.security import login_rate_limiter

    # Invalid bearer token must be rejected with 401 (no silent fallback)
    bad_auth = client.post(
        "/api/v1/evidence/seal/M-HYD-2026-01/EV-UNAUTH-01",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert bad_auth.status_code == 401
    assert bad_auth.json()["error"] == "HTTP_401"

    # Login rate limiter triggers 429 after 20 attempts/min
    login_rate_limiter.reset()
    try:
        for _ in range(20):
            r = client.post("/api/v1/auth/login", json={"username": "operator", "password": "wrong"})
            assert r.status_code == 401
        r_limited = client.post("/api/v1/auth/login", json={"username": "operator", "password": "wrong"})
        assert r_limited.status_code == 429
        assert r_limited.json()["error"] == "HTTP_429"
    finally:
        login_rate_limiter.reset()


def test_live_source_unreachable_rtsp_returns_503_and_reverts():
    before = client.get("/api/v1/telemetry/latest").json()["source_video"]
    # Invalid scheme -> 400
    bad = client.post("/api/v1/media/live_source", data={"source": "ftp://invalid/stream"})
    assert bad.status_code == 400
    assert bad.json()["error"] == "HTTP_400"

    # Unreachable RTSP URL -> 503 with clean JSON error and intact previous clip
    unreachable = client.post(
        "/api/v1/media/live_source",
        data={"source": "rtsp://127.0.0.1:1/nonexistent_stream"},
    )
    assert unreachable.status_code == 503
    body = unreachable.json()
    assert body["error"] == "HTTP_503"
    assert "Reverted to" in body["detail"]

    after = client.get("/api/v1/telemetry/latest").json()["source_video"]
    assert after == before


def test_corrupt_jpeg_watchlist_upload_returns_422():
    res = client.post(
        "/api/v1/missions/M-HYD-2026-01/watchlist",
        data={"target_id": "WL-CORRUPT-JPG", "target_name": "Corrupt JPEG"},
        files={"file": ("corrupt.jpg", b"\xff\xd8\xff\xe0CORRUPT_JPEG_DATA", "image/jpeg")},
    )
    assert res.status_code == 422
    body = res.json()
    assert body["error"] == "CORRUPT_IMAGE"
    assert body["detail"] == "Uploaded image could not be decoded."


def test_cap_v12_maoc_agencies_and_red_crush_auto_recommend():
    from backend import app as gateway

    mission_id = "M-HYD-2026-01"
    gateway.hitl_alerts[mission_id] = [
        {
            "alert_id": "ALRT-MAOC-1",
            "mission_id": mission_id,
            "target_id": "TRK-MAOC-1",
            "type": "WATCHLIST_MATCH",
            "title": "Watchlist Hit",
            "modality": "HSV Torso Re-ID",
            "confidence": 0.85,
            "status": "OFFICER_CONFIRMED",
            "location": "Tank Bund",
        },
        {
            "alert_id": "ALRT-MAOC-CRUSH",
            "mission_id": mission_id,
            "target_id": "CROWD-01",
            "type": "RED_CRUSH_WARNING",
            "title": "Crowd Crush Threshold Exceeded",
            "modality": "Farneback Optical Flow",
            "confidence": 0.95,
            "status": "OFFICER_CONFIRMED",
            "location": "NTR Marg",
        },
    ]

    r1 = client.post(
        "/api/v1/alerts/ALRT-MAOC-1/dispatch_cap",
        json={"agencies": ["IPCC_STATE_POLICE", "TRAFFIC_POLICE", "HYDRAA_DISASTER"]},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["maoc_agencies"] == ["IPCC_STATE_POLICE", "TRAFFIC_POLICE", "HYDRAA_DISASTER"]
    assert "<valueName>maoc_agencies</valueName>" in d1["cap_xml"]
    assert "<value>IPCC_STATE_POLICE,TRAFFIC_POLICE,HYDRAA_DISASTER</value>" in d1["cap_xml"]

    # RED_CRUSH_WARNING auto-recommends MEDICAL_EMS + TRAFFIC_POLICE alongside IPCC_STATE_POLICE
    r2 = client.post("/api/v1/alerts/ALRT-MAOC-CRUSH/dispatch_cap")
    assert r2.status_code == 200
    d2 = r2.json()
    assert set(["IPCC_STATE_POLICE", "MEDICAL_EMS", "TRAFFIC_POLICE"]).issubset(set(d2["maoc_agencies"]))
    assert "<valueName>maoc_agencies</valueName>" in d2["cap_xml"]
    assert "MEDICAL_EMS" in d2["cap_xml"] and "TRAFFIC_POLICE" in d2["cap_xml"]
    client.post("/api/v1/demo/reset")


def test_telemetry_preserves_yaw_and_truth_in_ai_labels():
    client.post("/api/v1/demo/reset")
    res = client.post("/api/v1/telemetry", json={
        "mission_id": "M-HYD-2026-01",
        "frame_seq": 10,
        "lat": 17.4239,
        "lon": 78.4738,
        "alt_m": 50.0,
        "pitch_deg": -30.0,
        "yaw_deg": 247.5,
        "timestamp": 2000.0,
    })
    assert res.status_code == 200
    latest = client.get("/api/v1/telemetry/latest").json()
    assert latest["drone"]["yaw_deg"] == 247.5
    qg = latest["quality_gate"]
    assert "HSV Torso Re-ID" in qg["active_modality"]
    assert "ArcFace" not in qg["active_modality"] and "OSNet" not in qg["active_modality"]
    checker = np.zeros((80, 80, 3), dtype=np.uint8)
    checker[::2, ::2] = 255
    checker[1::2, 1::2] = 255
    qg_pass = evaluate_face_quality_gate(checker, pitch_deg=-30.0).to_dict()
    assert qg_pass["allow_frt"] is True
    assert "Face Quality Gate" in qg_pass["status_pill"]
    assert "HSV Torso Re-ID" in qg_pass["active_modality"]
    client.post("/api/v1/demo/reset")


def test_security_headers_cache_and_download_dispositions(tmp_path, monkeypatch):
    import re
    from backend import app as gateway

    # 1. API observability headers & no-store caching
    metrics_res = client.get("/api/v1/system/metrics")
    assert metrics_res.status_code == 200
    assert metrics_res.headers.get("x-content-type-options") == "nosniff"
    assert metrics_res.headers.get("x-frame-options") == "DENY"
    assert metrics_res.headers.get("referrer-policy") == "no-referrer"
    assert metrics_res.headers.get("cache-control") == "no-store"

    # 2. Hashed frontend /assets/* bundle allows immutable caching
    idx_res = client.get("/")
    if idx_res.status_code == 200:
        m = re.search(r'(?:src|href)=["\'](/assets/[^"\']+)["\']', idx_res.text)
        if m:
            asset_res = client.get(m.group(1))
            assert asset_res.status_code == 200
            assert "immutable" in asset_res.headers.get("cache-control", "")
            assert asset_res.headers.get("x-content-type-options") == "nosniff"

    # 3. Strict Content-Disposition, MIME types, and no-store on PDF, Clip, AAR, CAP XML downloads
    isolated_vault = BSA2023EvidenceVault(storage_dir=str(tmp_path / "hdr_vault"))
    monkeypatch.setattr(gateway, "vault", isolated_vault)
    isolated_vault.ingest_frame_bytes(1, b"HEADER_TEST_FRAME_BYTES")
    seal_res = client.post("/api/v1/evidence/seal/M-HYD-2026-01/EV-HDR-01")
    assert seal_res.status_code == 200

    pdf_res = client.get("/api/v1/evidence/EV-HDR-01/download_pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers.get("content-type") == "application/pdf"
    assert pdf_res.headers.get("content-disposition") == 'attachment; filename="GarudaSense_BSA63_EV-HDR-01.pdf"'
    assert pdf_res.headers.get("cache-control") == "no-store"

    clip_res = client.get("/api/v1/evidence/EV-HDR-01/download_clip")
    assert clip_res.status_code == 200
    assert clip_res.headers.get("content-type") == "application/octet-stream"
    assert clip_res.headers.get("content-disposition") == 'attachment; filename="GarudaSense_Sealed_EV-HDR-01.bin"'
    assert clip_res.headers.get("cache-control") == "no-store"

    aar_res = client.get("/api/v1/missions/M-HYD-2026-01/aar.pdf")
    assert aar_res.status_code == 200
    assert aar_res.headers.get("content-type") == "application/pdf"
    assert aar_res.headers.get("content-disposition") == 'attachment; filename="GarudaSense_AAR_M-HYD-2026-01.pdf"'
    assert aar_res.headers.get("cache-control") == "no-store"

    gateway.hitl_alerts["M-HYD-2026-01"] = [{
        "alert_id": "ALRT-HDR-01",
        "mission_id": "M-HYD-2026-01",
        "target_id": "TRK-HDR",
        "type": "GEOFENCE_INTRUSION",
        "title": "Header Verification Alert",
        "modality": "Geofence",
        "confidence": 0.9,
        "status": "OFFICER_CONFIRMED",
        "timestamp_utc": "2026-11-29T00:00:00+00:00",
        "location": "Sector-4",
    }]
    cap_dispatch = client.post("/api/v1/alerts/ALRT-HDR-01/dispatch_cap")
    assert cap_dispatch.status_code == 200
    xml_res = client.get("/api/v1/alerts/ALRT-HDR-01/cap.xml")
    assert xml_res.status_code == 200
    assert xml_res.headers.get("content-type") == "application/xml; charset=utf-8"
    assert xml_res.headers.get("content-disposition") == 'attachment; filename="Dial112_CAPv12_ALRT-HDR-01.xml"'
    assert xml_res.headers.get("cache-control") == "no-store"
    client.post("/api/v1/demo/reset")


def test_empty_buffer_seal_returns_409(tmp_path, monkeypatch):
    from backend import app as gateway

    empty_vault = BSA2023EvidenceVault(storage_dir=str(tmp_path / "empty_vault"))
    monkeypatch.setattr(gateway, "vault", empty_vault)
    res = client.post("/api/v1/evidence/seal/M-HYD-2026-01/EV-EMPTY-409")
    assert res.status_code == 409
    body = res.json()
    assert body["error"] == "HTTP_409"
    assert "RAM ring buffer is empty" in body["detail"]
    assert empty_vault.get_sealed_certificate("EV-EMPTY-409") is None


def test_idempotent_cap_v12_dispatch(tmp_path, monkeypatch):
    from backend import app as gateway
    from backend.db import GarudaSenseDB
    import backend.routers.missions as missions_mod

    isolated_db = GarudaSenseDB(db_path=str(tmp_path / "idem_cap.db"))
    isolated_db.save_mission({"mission_id": "M-HYD-2026-01", "status": "REPLAY"})
    monkeypatch.setattr(missions_mod, "db", isolated_db)

    gateway.hitl_alerts["M-HYD-2026-01"] = [{
        "alert_id": "ALRT-IDEM-01",
        "mission_id": "M-HYD-2026-01",
        "target_id": "TRK-009",
        "type": "GEOFENCE_INTRUSION",
        "title": "Idempotency Zone Intrusion",
        "modality": "Geofence",
        "confidence": 0.88,
        "status": "OFFICER_CONFIRMED",
        "timestamp_utc": "2026-11-29T00:00:00+00:00",
        "location": "Sector-4 Barricade",
    }]

    r1 = client.post("/api/v1/alerts/ALRT-IDEM-01/dispatch_cap")
    assert r1.status_code == 200
    d1 = r1.json()
    logs_after_first = isolated_db.load_hitl_audit_log("M-HYD-2026-01")
    assert len(logs_after_first) == 1

    # Second identical POST must return exact same CAP dispatch without duplicating audit logs
    r2 = client.post("/api/v1/alerts/ALRT-IDEM-01/dispatch_cap")
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["cap_json"]["identifier"] == d1["cap_json"]["identifier"]
    assert d2["cap_xml"] == d1["cap_xml"]
    assert d2["assigned_unit"] == d1["assigned_unit"]
    assert len(isolated_db.load_hitl_audit_log("M-HYD-2026-01")) == 1
    client.post("/api/v1/demo/reset")


def test_strict_input_sanitization_and_nan_rejection():
    # 1. Whitespace-only strings rejected cleanly with HTTP 422
    ws_target = client.post(
        "/api/v1/missions/M-HYD-2026-01/watchlist",
        data={"target_id": "WL-WS-1", "target_name": "   ", "upper_color": "Red", "lower_color": "Black"},
    )
    assert ws_target.status_code == 422

    ws_color = client.post(
        "/api/v1/missions/M-HYD-2026-01/watchlist",
        data={"target_id": "WL-WS-2", "target_name": "Valid Name", "upper_color": "   ", "lower_color": "Black"},
    )
    assert ws_color.status_code == 422

    ws_id = client.post(
        "/api/v1/missions/M-HYD-2026-01/watchlist",
        data={"target_id": "   ", "target_name": "Valid Name", "upper_color": "Red", "lower_color": "Black"},
    )
    assert ws_id.status_code == 422

    # 2. Leading/trailing whitespace is cleanly trimmed on watchlist entries & IDs
    trimmed = client.post(
        "/api/v1/missions/%20M-HYD-2026-01%20/watchlist",
        data={"target_id": " WL-TRIM-01 ", "target_name": "  Trimmed Target  ", "upper_color": " Navy Blue ", "lower_color": " Black Denim "},
    )
    assert trimmed.status_code == 200
    t_rec = trimmed.json()["target"]
    assert t_rec["target_id"] == "WL-TRIM-01"
    assert t_rec["target_name"] == "Trimmed Target"
    assert t_rec["upper_color"] == "Navy Blue"
    assert t_rec["lower_color"] == "Black Denim"

    # 3. Non-finite floats (NaN / Infinity) & out-of-range telemetry rejected with 422
    nan_payload = b'{"mission_id":"M-HYD-2026-01","frame_seq":1,"lat":NaN,"lon":78.4,"alt_m":50.0,"pitch_deg":-30.0,"yaw_deg":90.0}'
    r_nan = client.post("/api/v1/telemetry", content=nan_payload, headers={"Content-Type": "application/json"})
    assert r_nan.status_code == 422

    inf_payload = b'{"mission_id":"M-HYD-2026-01","frame_seq":1,"lat":17.4,"lon":78.4,"alt_m":50.0,"pitch_deg":-30.0,"yaw_deg":Infinity}'
    r_inf = client.post("/api/v1/telemetry", content=inf_payload, headers={"Content-Type": "application/json"})
    assert r_inf.status_code == 422

    bad_alt = client.post("/api/v1/telemetry", json={
        "mission_id": "M-HYD-2026-01", "frame_seq": 1, "lat": 17.4, "lon": 78.4, "alt_m": 5001.0, "pitch_deg": -30.0, "yaw_deg": 0.0,
    })
    assert bad_alt.status_code == 422

    ws_mission = client.post("/api/v1/telemetry", json={
        "mission_id": "   ", "frame_seq": 1, "lat": 17.4, "lon": 78.4, "alt_m": 50.0, "pitch_deg": -30.0, "yaw_deg": 0.0,
    })
    assert ws_mission.status_code == 422
    client.post("/api/v1/demo/reset")


def test_cap_v12_xml_escaping_and_forensic_pdf_layout(tmp_path, monkeypatch):
    import base64
    import re
    import xml.etree.ElementTree as ET
    import zlib
    from backend import app as gateway
    from backend.db import GarudaSenseDB
    from backend.pdf_generator import generate_mission_aar_pdf
    from backend.routers import missions as missions_mod

    def _extract_pdf_stream_text(raw_pdf: bytes) -> str:
        chunks = []
        for match in re.finditer(rb"stream\r?\n(.*?)endstream", raw_pdf, flags=re.S):
            stream = match.group(1).strip()
            candidates = [stream]
            if stream.endswith(b"~>"):
                try:
                    candidates.insert(0, base64.a85decode(stream[:-2], adobe=False))
                except ValueError:
                    pass
            decoded = None
            for cand in candidates:
                try:
                    decoded = zlib.decompress(cand).decode("latin1", errors="ignore")
                    break
                except zlib.error:
                    continue
            chunks.append(decoded if decoded is not None else stream.decode("latin1", errors="ignore"))
        return "\n".join(chunks)

    # 1. CAP v1.2 XML escaping & namespace validation with special characters (<, >, &, ", control char)
    client.post("/api/v1/demo/reset")
    mission_id = "M-HYD-2026-01"
    alert_id = "ALRT-XML-SPECIAL-01"
    isolated_db = GarudaSenseDB(db_path=str(tmp_path / "xml_pdf.db"))
    isolated_db.save_mission({"mission_id": mission_id, "status": "REPLAY"})
    monkeypatch.setattr(missions_mod, "db", isolated_db)

    gateway.hitl_alerts[mission_id] = [{
        "alert_id": alert_id,
        "mission_id": mission_id,
        "target_id": "TRK-XML",
        "type": "RED_CRUSH_WARNING",
        "title": 'Crowd Surge <Gate & North> "VIP" Zone',
        "modality": "Crowd Density & Flow",
        "confidence": 0.92,
        "status": "OFFICER_CONFIRMED",
        "officer_notes": "Dispatch EMS & Police <Sector-1> \"Urgent\"\x07",
        "timestamp_utc": "2026-11-29T12:00:00+00:00",
        "location": "Tank Bund <East> & Necklace Rd",
    }]

    dispatch_res = client.post(f"/api/v1/alerts/{alert_id}/dispatch_cap")
    assert dispatch_res.status_code == 200
    xml_res = client.get(f"/api/v1/alerts/{alert_id}/cap.xml")
    assert xml_res.status_code == 200
    assert "application/xml" in xml_res.headers["content-type"]

    cap_ns = "urn:oasis:names:tc:emergency:cap:1.2"
    ns = {"cap": cap_ns}
    root = ET.fromstring(xml_res.text)
    assert root.tag == f"{{{cap_ns}}}alert"
    for req_tag in ("identifier", "sender", "sent", "status", "msgType", "scope"):
        el = root.find(f"cap:{req_tag}", ns)
        assert el is not None and el.text
    info = root.find("cap:info", ns)
    assert info is not None
    for info_tag in ("category", "event", "urgency", "severity", "certainty", "senderName", "headline", "description"):
        el = info.find(f"cap:{info_tag}", ns)
        assert el is not None and el.text
    assert '<Gate & North>' in info.find("cap:event", ns).text
    assert 'Dispatch EMS & Police <Sector-1> "Urgent"' in info.find("cap:description", ns).text
    area = info.find("cap:area", ns)
    assert area is not None
    assert "Tank Bund <East> & Necklace Rd" == area.find("cap:areaDesc", ns).text
    assert area.find("cap:circle", ns).text and area.find("cap:polygon", ns).text

    # 2. BSA-63 PDF validation: %PDF-, >1500 bytes, split 32-char hash halves & Page 1 of 1 footer
    digest_bundle = "0123456789abcdef0123456789abcdef" + "fedcba9876543210fedcba9876543210"
    digest_merkle = "abcdef0123456789abcdef0123456789" + "9876543210fedcba9876543210fedcba"
    cert = {
        "evidence_id": "EV-FORENSIC-WRAP-01",
        "mission_id": mission_id,
        "device_identifier": "UAV-HYD-DFR-01",
        "frame_range": [1, 120],
        "total_frames_sealed": 120,
        "buffer_duration_seconds": 8.0,
        "raw_file_sha256": digest_bundle,
        "raw_file_size_bytes": 65536,
        "merkle_root_sha256": digest_merkle,
        "chained_ledger_sha256": "c" * 64,
        "previous_ledger_sha256": "0" * 64,
        "sealed_utc": "2026-11-29T12:00:00+00:00",
        "requested_by": "TGICCC Inspector",
        "first_ingested_utc": "2026-11-29T11:59:52+00:00",
        "last_ingested_utc": "2026-11-29T12:00:00+00:00",
        "custodian_notes": "Verification <A & B> long_token_" + ("x" * 90),
    }
    bsa_pdf_path = tmp_path / "bsa63_wrapped.pdf"
    generate_bsa63_pdf(cert, bsa_pdf_path)
    bsa_bytes = bsa_pdf_path.read_bytes()
    assert bsa_bytes.startswith(b"%PDF-")
    assert len(bsa_bytes) > 1500
    bsa_streams = _extract_pdf_stream_text(bsa_bytes)
    assert "TGICCC / GarudaSense" in bsa_streams
    assert "Page 1 of 1" in bsa_streams
    assert "0123456789abcdef0123456789abcdef" in bsa_streams
    assert "fedcba9876543210fedcba9876543210" in bsa_streams

    # 3. Mission AAR PDF (endpoint + multi-page layout test): %PDF-, >1500 bytes, Page X of Y
    aar_res = client.get(f"/api/v1/missions/{mission_id}/aar.pdf")
    assert aar_res.status_code == 200
    assert aar_res.content.startswith(b"%PDF-")
    assert len(aar_res.content) > 1500

    multi_events = [
        {
            "timestamp": f"2026-11-29T12:00:{i:02d}+00:00",
            "type_id": f"CAP_DISPATCH / ALRT-MULTI-{i:03d}",
            "summary": f"Confirmed surge alert #{i} <Sector & Zone> longhash_{digest_bundle}",
        }
        for i in range(36)
    ]
    aar_multi_path = tmp_path / "aar_multipage.pdf"
    generate_mission_aar_pdf(
        {
            "mission_id": mission_id,
            "purpose_code": "TGICCC-SMART-SAFETY-2026",
            "started_utc": "2026-11-29T11:00:00+00:00",
            "exported_utc": "2026-11-29T12:30:00+00:00",
            "events": multi_events,
            "sealed_evidence": [{"evidence_id": "EV-MULTI-01", "total_frames_sealed": 120, "merkle_root_sha256": digest_merkle}],
        },
        aar_multi_path,
    )
    aar_multi_bytes = aar_multi_path.read_bytes()
    assert aar_multi_bytes.startswith(b"%PDF-")
    assert len(aar_multi_bytes) > 1500
    aar_streams = _extract_pdf_stream_text(aar_multi_bytes)
    assert "TGICCC / GarudaSense" in aar_streams
    page_match = re.search(r"Page 1 of (\d+)", aar_streams)
    assert page_match is not None
    total_pages = int(page_match.group(1))
    assert total_pages >= 2
    for page_num in range(1, total_pages + 1):
        assert f"Page {page_num} of {total_pages}" in aar_streams
    assert "abcdef0123456789abcdef0123456789" in aar_streams
    assert "9876543210fedcba9876543210fedcba" in aar_streams
    client.post("/api/v1/demo/reset")


def test_lifespan_shutdown_sqlite_wal_and_upload_cleanup(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from backend import app as gateway
    from backend.db import GarudaSenseDB
    import backend.routers.media as media_mod

    # 1. SQLite WAL mode, synchronous=NORMAL, foreign_keys=ON, busy_timeout=10000 & concurrent access
    concurrent_db = GarudaSenseDB(db_path=str(tmp_path / "wal_concurrency.db"))
    concurrent_db.save_mission({"mission_id": "M-WAL-01", "status": "ACTIVE"})
    with concurrent_db._connect() as conn:
        assert str(conn.execute("PRAGMA journal_mode;").fetchone()[0]).lower() == "wal"
        assert int(conn.execute("PRAGMA synchronous;").fetchone()[0]) == 1  # NORMAL
        assert int(conn.execute("PRAGMA foreign_keys;").fetchone()[0]) == 1
        assert int(conn.execute("PRAGMA busy_timeout;").fetchone()[0]) == 10000

    def _worker_rw(idx: int):
        concurrent_db.save_alert("M-WAL-01", {
            "alert_id": f"ALRT-CONC-{idx:03d}",
            "mission_id": "M-WAL-01",
            "status": "PENDING_CONFIRMATION",
        })
        return len(concurrent_db.load_hitl_alerts().get("M-WAL-01", []))

    with ThreadPoolExecutor(max_workers=8) as pool:
        counts = list(pool.map(_worker_rw, range(24)))
    assert max(counts) == 24

    # /healthz runs SELECT 1 against garudasense.db
    hz = client.get("/healthz")
    assert hz.status_code == 200
    assert hz.json()["db_status"] == "ok"

    # 2. Background VideoCapture reader daemon + clean FastAPI lifespan shutdown & restart
    with TestClient(gateway.app) as scoped_client:
        assert scoped_client.get("/api/v1/telemetry/latest").status_code == 200
        assert gateway.cv_pipeline._reader_thread is not None
        assert gateway.cv_pipeline._reader_thread.daemon is True
    assert gateway.cv_pipeline.cap is None
    assert gateway.cv_pipeline._reader_thread is None
    assert gateway.stream_state["is_running"] is False

    # Re-open via reset and verify upload rolling cap + clean Reset Demo purge
    tmp_uploads = tmp_path / "uploads"
    tmp_uploads.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(media_mod, "UPLOADS_DIR", str(tmp_uploads))
    for i in range(media_mod.MAX_UPLOADED_VIDEOS + 3):
        f = tmp_uploads / f"upload_{i:02d}.mp4"
        f.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        os.utime(f, (1000 + i, 1000 + i))

    pruned = media_mod.cleanup_uploads_dir(clear_all=False, keep_filenames={f"upload_{media_mod.MAX_UPLOADED_VIDEOS + 2:02d}.mp4"})
    assert pruned == 3
    assert len(list(tmp_uploads.iterdir())) == media_mod.MAX_UPLOADED_VIDEOS

    reset_res = client.post("/api/v1/demo/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["purged_uploads"] == media_mod.MAX_UPLOADED_VIDEOS
    assert list(tmp_uploads.iterdir()) == []
    assert gateway.cv_pipeline.cap is not None and gateway.cv_pipeline.cap.isOpened()


def test_hitl_alert_state_machine_transitions_and_audit_trail(tmp_path, monkeypatch):
    from backend import app as gateway
    from backend.db import GarudaSenseDB
    from backend.routers import missions as missions_mod

    isolated_db = GarudaSenseDB(db_path=str(tmp_path / "hitl_fsm.db"))
    isolated_db.save_mission({"mission_id": "M-HYD-2026-01", "status": "REPLAY", "created_at": "2026-11-29T00:00:00+00:00"})
    monkeypatch.setattr(missions_mod, "db", isolated_db)

    login_res = client.post("/api/v1/auth/login", json={"username": "operator", "password": "operator123"})
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    gateway.hitl_alerts["M-HYD-2026-01"] = [
        {
            "alert_id": "ALRT-FSM-1",
            "mission_id": "M-HYD-2026-01",
            "target_id": "TRK-101",
            "type": "GEOFENCE_INTRUSION",
            "title": "Perimeter Breach",
            "modality": "Geofence",
            "confidence": 0.91,
            "status": "PENDING_REVIEW",
            "timestamp_utc": "2026-11-29T00:00:00+00:00",
            "location": "Sector 4",
        },
        {
            "alert_id": "ALRT-FSM-2",
            "mission_id": "M-HYD-2026-01",
            "target_id": "TRK-102",
            "type": "WATCHLIST_MATCH",
            "title": "False Positive Match",
            "modality": "HSV Torso Re-ID",
            "confidence": 0.72,
            "status": "PENDING_REVIEW",
            "timestamp_utc": "2026-11-29T00:00:01+00:00",
            "location": "Gate 2",
        },
    ]

    # Illegal direct dispatch before officer confirmation -> 409 Conflict
    pre_disp = client.post("/api/v1/alerts/ALRT-FSM-1/dispatch_cap")
    assert pre_disp.status_code == 409

    # Valid: PENDING_REVIEW -> OFFICER_CONFIRMED
    conf = client.post(
        "/api/v1/missions/M-HYD-2026-01/alerts/ALRT-FSM-1/action",
        json={"action": "CONFIRM", "officer_notes": "Confirmed perimeter breach"},
        headers=headers,
    )
    assert conf.status_code == 200
    assert conf.json()["alert"]["status"] == "OFFICER_CONFIRMED"

    # Illegal: dismissing an already-confirmed alert -> 409 Conflict
    bad_dismiss_conf = client.post(
        "/api/v1/missions/M-HYD-2026-01/alerts/ALRT-FSM-1/action",
        json={"action": "DISMISS", "officer_notes": "Cannot dismiss"},
        headers=headers,
    )
    assert bad_dismiss_conf.status_code == 409

    # Valid: OFFICER_CONFIRMED -> DISPATCHED_DIAL112 (and idempotent on repeat)
    disp1 = client.post("/api/v1/alerts/ALRT-FSM-1/dispatch_cap")
    assert disp1.status_code == 200
    assert gateway.hitl_alerts["M-HYD-2026-01"][0]["status"] == "DISPATCHED_DIAL112"
    disp2 = client.post("/api/v1/alerts/ALRT-FSM-1/dispatch_cap")
    assert disp2.status_code == 200
    assert disp2.json()["cap_json"]["identifier"] == disp1.json()["cap_json"]["identifier"]

    # Illegal: dismissing an already-dispatched alert -> 409 Conflict
    bad_dismiss_disp = client.post(
        "/api/v1/missions/M-HYD-2026-01/alerts/ALRT-FSM-1/action",
        json={"action": "DISMISS", "officer_notes": "Too late"},
        headers=headers,
    )
    assert bad_dismiss_disp.status_code == 409

    # Valid: PENDING_REVIEW -> OFFICER_DISMISSED
    dis = client.post(
        "/api/v1/missions/M-HYD-2026-01/alerts/ALRT-FSM-2/action",
        json={"action": "DISMISS", "officer_notes": "Cleared"},
        headers=headers,
    )
    assert dis.status_code == 200
    assert dis.json()["alert"]["status"] == "OFFICER_DISMISSED"

    # Illegal: confirming or dispatching an OFFICER_DISMISSED alert -> 409 Conflict
    bad_reconfirm = client.post(
        "/api/v1/missions/M-HYD-2026-01/alerts/ALRT-FSM-2/action",
        json={"action": "CONFIRM", "officer_notes": "Re-open"},
        headers=headers,
    )
    assert bad_reconfirm.status_code == 409
    bad_disp_dismissed = client.post("/api/v1/alerts/ALRT-FSM-2/dispatch_cap")
    assert bad_disp_dismissed.status_code == 409

    # Audit log must record the exact non-duplicated transition sequence with required columns
    rows = list(reversed(isolated_db.load_hitl_audit_log("M-HYD-2026-01")))
    assert [(r["alert_id"], r["prev_status"], r["new_status"]) for r in rows] == [
        ("ALRT-FSM-1", "PENDING_REVIEW", "OFFICER_CONFIRMED"),
        ("ALRT-FSM-1", "OFFICER_CONFIRMED", "DISPATCHED_DIAL112"),
        ("ALRT-FSM-2", "PENDING_REVIEW", "OFFICER_DISMISSED"),
    ]
    for r in rows:
        assert r["actor"]
        assert r["timestamp_utc"]

    # AAR PDF renders without error using the SQLite audit sequence
    aar_res = client.get("/api/v1/missions/M-HYD-2026-01/aar.pdf")
    assert aar_res.status_code == 200
    assert aar_res.content.startswith(b"%PDF")
    client.post("/api/v1/demo/reset")


def test_request_correlation_id_and_global_500_handler(monkeypatch):
    from pathlib import Path
    from backend import app as gateway

    # 1. Auto-generated X-Request-ID on /healthz + structured access log
    hz = client.get("/healthz")
    assert hz.status_code == 200
    generated_id = hz.headers.get("X-Request-ID")
    assert generated_id and generated_id.startswith("req-")

    # 2. Valid incoming X-Request-ID is echoed back cleanly, invalid CRLF/junk is replaced
    echoed = client.get("/healthz", headers={"X-Request-ID": "tgiccc-probe-42"})
    assert echoed.status_code == 200
    assert echoed.headers.get("X-Request-ID") == "tgiccc-probe-42"

    invalid = client.get("/healthz", headers={"X-Request-ID": "../bad$id!"})
    assert invalid.status_code == 200
    assert invalid.headers.get("X-Request-ID") != "../bad$id!"
    assert invalid.headers.get("X-Request-ID", "").startswith("req-")

    # 3. Unhandled exception returns sanitized JSON 500 with request_id (no raw traceback leaked)
    def _boom():
        raise RuntimeError("Simulated internal subsystem failure")

    monkeypatch.setattr(gateway.db, "get_health_details", _boom)
    with TestClient(gateway.app, raise_server_exceptions=False) as err_client:
        res_500 = err_client.get("/api/v1/system/metrics", headers={"X-Request-ID": "sre-err-99"})
    assert res_500.status_code == 500
    body = res_500.json()
    assert body["error"] == "INTERNAL_ERROR"
    assert body["request_id"] == "sre-err-99"
    assert body["detail"] == "Unexpected server error"
    assert "Traceback" not in res_500.text
    assert "Simulated internal subsystem failure" not in res_500.text

    # 4. Verify structured correlation fields & traceback logged in active garudasense.log
    from backend import state as state_mod

    for h in gateway.audit_logger.handlers:
        h.flush()
    log_text = (Path(state_mod.LOGS_DIR) / "garudasense.log").read_text(encoding="utf-8")
    assert "request_id=tgiccc-probe-42" in log_text
    assert "path=/healthz" in log_text
    assert "status_code=200" in log_text
    assert "duration_ms=" in log_text
    assert "UNHANDLED_ERROR request_id=sre-err-99" in log_text
    client.post("/api/v1/demo/reset")






def test_openapi_schema_metadata_tags_and_static_export():
    """Verify OpenAPI metadata, strict 5-tag grouping, route summaries, and docs/openapi.json sync."""
    from pathlib import Path

    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()

    info = spec.get("info", {})
    assert "GarudaSense" in info.get("title", "")
    assert info.get("version")
    assert info.get("summary")
    desc = info.get("description", "")
    assert "JWT" in desc
    assert "BSA-2023" in desc
    assert "CAP v1.2" in desc

    allowed_tags = {
        "Auth",
        "Missions & HITL",
        "Forensics & BSA-63",
        "Media & Edge CV",
        "System Health",
    }
    declared_tags = {t["name"] for t in spec.get("tags", [])}
    assert declared_tags == allowed_tags

    http_methods = {"get", "post", "put", "patch", "delete", "options", "head"}
    op_count = 0
    for path, methods in spec.get("paths", {}).items():
        for method, operation in methods.items():
            if method.lower() not in http_methods:
                continue
            op_count += 1
            op_tags = operation.get("tags") or []
            assert len(op_tags) == 1, f"Route {method.upper()} {path} has invalid tags: {op_tags}"
            assert op_tags[0] in allowed_tags, f"Route {method.upper()} {path} uses disallowed tag: {op_tags[0]}"
            op_summary = (operation.get("summary") or "").strip()
            assert op_summary and "\n" not in op_summary, (
                f"Route {method.upper()} {path} missing concise 1-line summary"
            )

    assert op_count >= 30

    static_spec_path = Path(__file__).resolve().parent.parent / "docs" / "openapi.json"
    assert static_spec_path.is_file()
    static_spec = json.loads(static_spec_path.read_text(encoding="utf-8"))
    assert static_spec == spec
