# GarudaSense — QA & Verification Test Report

**Timestamp:** 2026-11-29  
**Test Suite:** `python -m pytest -v`, `tests/verify_video_replay.py`, `tests/verify_full_stack.py`  
**Overall Verdict:** **PASS** (Zero regressions)

---

## 1. Automated Unit & Integration Matrix (`python -m pytest -v`)

**Result:** **45 passed, 0 failed** in `10.74s`.

| Test File | Scope Covered | Tests | Status |
|---|---|---:|---|
| `tests/test_garudasense.py` | API health, JWT auth, Quality Gate, GIS homography, Farneback turbulence, privacy blur, BSA-2023 vault & PDF, multipart tamper audit, HSV watchlist Re-ID, flow overlay, CAP v1.2 dispatch & 409 guard, geofence dwell & trails, cross-drone handover & reset, FRV/2W Haversine routing, CLAHE/thermal vision modes, predictive crush ETA, Mission AAR PDF, GPS spoof guard, 10s alert dedup, DPDP purge, SQLite persistence, malformed inputs, 3× concurrent WebSocket stress | 33 | **PASS** |
| `tests/test_motion_supported_people.py` | Motion-aligned people tracking, reset clearing, small-box calibration, patch check, cached blur kernels | 5 | **PASS** |
| `tests/test_aerial_support.py` | Weak/strong box confirmation rules, 1-to-1 matching, vehicle exclusion | 3 | **PASS** |
| `tests/test_evidence_upload.py` | Independent uploaded byte verification, vault restart persistence, duplicate ID 409 rejection | 2 | **PASS** |
| `tests/test_aerial_cpu.py` | Aerial thresholds & CPU fallback | 1 | **PASS** |
| `tests/test_visdrone_scoring.py` | Duplicate FP scoring & ignore-region exclusion | 1 | **PASS** |

---

## 2. Live Server Video Replay & Low-BW Matrix (`tests/verify_video_replay.py`)

Measured end-to-end over HTTP + live WebSocket against `uvicorn backend.app:app`:

| Bundled Video | Video Mode FPS | Video Payload | Low-BW Mode FPS | Low-BW Payload | Sealed Bundle | Status |
|---|---:|---:|---:|---:|---:|---|
| `surveillance_sample_1.mp4` | 7.14 FPS | 143.12 kB/s | 10.19 FPS | **7.59 kB/s** | 576,187 B | **PASS** |
| `surveillance_sample_2.mp4` | 5.07 FPS | 97.45 kB/s | 3.84 FPS | **2.86 kB/s** | 548,799 B | **PASS** |
| `VisDrone-val-uav0000086_00000_v.avi` | 6.14 FPS | 1,350.09 kB/s | 6.59 FPS | **5.46 kB/s** | 6,375,059 B | **PASS** |
| `VisDrone-val-uav0000339_00001_v.avi` | 5.35 FPS | 1,311.58 kB/s | 5.53 FPS | **4.57 kB/s** | 7,240,450 B | **PASS** |

---

## 3. Full-Stack Cryptographic & API Audit (`tests/verify_full_stack.py`)

**Result:** **10/10 verification checks passed**:
1. `[PASS]` Healthz endpoint
2. `[PASS]` Operator JWT authentication
3. `[PASS]` Synchronized telemetry latest
4. `[PASS]` Real telemetry packet ingestion & WGS84 GeoJSON projection
5. `[PASS]` Media sources listing (genuine video files)
6. `[PASS]` BSA 2023 Sec 63(4) Evidence Sealing & SHA-256 Merkle root
7. `[PASS]` BSA-63 Section 63(4) Court Certificate PDF download
8. `[PASS]` Judicial Authenticity Verification (Real SHA-256 disk hashing)
9. `[PASS]` Judicial Tamper Detection Engine (Altered byte upload rejection)
10. `[PASS]` Frontend production build served on Port 8000

---

## 4. Pipeline CPU Throughput (`show_flow_overlay=True`, `853×480` Display)

- `uav0000086_00000_v` (200 frames, `edgefirst-yolov8s-openvino-int8-cpu` + 3rd-frame Farneback flow overlay + privacy blur): **15.67 FPS** (latest isolated run; `18.01 FPS` peak).
- `uav0000339_00001_v` (200 frames, same configuration): **14.71 FPS**.
