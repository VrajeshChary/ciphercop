# GarudaSense — QA & Verification Test Report

**Timestamp:** 2026-11-29T10:50:00+05:30
**Test Suites Executed:** `npm run build`, `python -m pytest -v`, `tests/verify_full_stack.py`, `POST /api/v1/demo/reset`, `tests/verify_video_replay.py`, Hostile Input Matrix, Chromium Headless UI/Map QA (`1280×720` & `1920×1080`)
**Overall Verdict:** **PASS** (`53/53` pytest, `10/10` full-stack, `4/4` replay clips, `4/4` hostile rejections, `0` browser console/page/network errors)

---

## 1. Summary PASS / FAIL Matrix

| QA Category | Check | Measured Result | Status |
|---|---|---|---|
| Frontend Build | `tsc -b && vite build` (`frontend/`) | Built in `569ms`, `0` TypeScript/Vite errors | **PASS** |
| Automated Suite | `python -m pytest -v` | **53 passed, 0 failed** in `39.81s` (`1` upstream `anyio` deprecation warning) | **PASS** |
| Live Full-Stack Audit | `python tests/verify_full_stack.py` | **10/10** checks passed | **PASS** |
| State Reset | `POST /api/v1/demo/reset` | HTTP `200` (`status: reset`, `total_frames: 0`) | **PASS** |
| Video Replay & Low-BW | `python tests/verify_video_replay.py` | **4/4** bundled clips passed + SHA-256 tamper checks verified | **PASS** |
| Hostile Input QA | 0-byte `.mp4` upload | HTTP `415` (`HTTP_415`) | **PASS** |
| Hostile Input QA | `.txt` renamed to `.mp4` upload | HTTP `415` (`HTTP_415`) | **PASS** |
| Hostile Input QA | Corrupt JPEG (`\xff\xd8\xff\xe0CORRUPT_JPEG_DATA`) | HTTP `422` (`CORRUPT_IMAGE`) | **PASS** |
| Hostile Input QA | Path-traversal `evidence_id` (`../etc/passwd`) | HTTP `400` (`HTTP_400`) | **PASS** |
| Browser QA (`1280×720`) | Console/page/network errors, overflow, MapLibre canvas | `0` console, `0` page errors, `0` failed net, `1280px` width, canvas `608.91 × 592.46 px` | **PASS** |
| Browser QA (`1920×1080`) | Console/page/network errors, overflow, MapLibre canvas | `0` console, `0` page errors, `0` failed net, `1920px` width, canvas `771.66 × 665.60 px` | **PASS** |

---

## 2. Automated Unit & Integration Matrix (`python -m pytest -v`)

**Result:** **53 passed, 0 failed** in `39.81s`.

| Test File | Scope Covered | Tests | Status |
|---|---|---:|---|
| `tests/test_garudasense.py` | API health (`db_status`, `db_row_counts`), JWT auth, Quality Gate, GIS homography, Farneback turbulence, privacy blur, BSA-2023 vault & PDF, multipart tamper audit, HSV watchlist Re-ID, flow overlay, CAP v1.2 dispatch & `409` guard, strict `AlertActionRequest` `422`, geofence dwell & trails, cross-drone handover & reset, FRV/2W Haversine routing, CLAHE/thermal modes, crush ETA, Mission AAR PDF, GPS spoof guard (`>45 m/s`), 10s alert dedup, DPDP purge preservation, SQLite WAL + FK + concurrency + audit log, RTSP `3s` `503` revert, corrupt JPEG `422`, `yaw_deg` + Truth-in-AI labels, 3× WebSocket clients | 41 | **PASS** |
| `tests/test_motion_supported_people.py` | Motion-aligned people tracking, reset clearing, small-box calibration, patch check, cached blur kernels | 5 | **PASS** |
| `tests/test_aerial_support.py` | Weak/strong box confirmation rules, 1-to-1 matching, vehicle exclusion | 3 | **PASS** |
| `tests/test_evidence_upload.py` | Independent uploaded byte verification, vault restart persistence, duplicate ID `409` rejection | 2 | **PASS** |
| `tests/test_aerial_cpu.py` | Aerial thresholds & CPU fallback | 1 | **PASS** |
| `tests/test_visdrone_scoring.py` | Duplicate FP scoring & ignore-region exclusion | 1 | **PASS** |

---

## 3. Live Server Video Replay & Low-BW Matrix (`tests/verify_video_replay.py`)

Measured end-to-end over HTTP + live WebSocket against `uvicorn backend.app:app --host 127.0.0.1 --port 8000` immediately after `POST /api/v1/demo/reset` (`HTTP 200`):

| Bundled Video | Video Mode FPS | Video Payload | Low-BW FPS | Low-BW Payload | Sealed Bundle | Verified SHA-256 Prefix | Status |
|---|---:|---:|---:|---:|---:|---|---|
| `surveillance_sample_1.mp4` | 10.44 FPS | 213.87 kB/s | 10.68 FPS | **11.34 kB/s** | 705,496 B | `4d0bc404...366210eed` | **PASS** |
| `surveillance_sample_2.mp4` | 10.51 FPS | 206.53 kB/s | 10.81 FPS | **11.50 kB/s** | 1,230,892 B | `a4d119a8...755e86d74` | **PASS** |
| `VisDrone-val-uav0000086_00000_v.avi` | 9.92 FPS | 1,021.67 kB/s | 10.61 FPS | **12.16 kB/s** | 4,158,673 B | `e4950ce1...1abce2ea` | **PASS** |
| `VisDrone-val-uav0000339_00001_v.avi` | 10.25 FPS | 667.41 kB/s | 10.26 FPS | **11.75 kB/s** | 6,162,768 B | `820baa9b...e9cda33e57` | **PASS** |

---

## 4. Full-Stack Cryptographic & API Audit (`tests/verify_full_stack.py`)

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

## 5. Hostile Input & Security Rejection Matrix

| Probe | Target Endpoint | HTTP Status | Response Body Summary | Verdict |
|---|---|---:|---|---|
| 0-byte `.mp4` | `POST /api/v1/media/upload` | **415** | `{"error": "HTTP_415", "detail": "Unsupported video media type: empty file."}` | **PASS** |
| `.txt` renamed to `.mp4` | `POST /api/v1/media/upload` | **415** | `{"error": "HTTP_415", "detail": "Unsupported video media type. Magic bytes must match MP4, MOV, AVI, or MKV."}` | **PASS** |
| Corrupt JPEG header | `POST /api/v1/missions/M-HYD-2026-01/watchlist` | **422** | `{"error": "CORRUPT_IMAGE", "detail": "Uploaded image could not be decoded."}` | **PASS** |
| `evidence_id="../etc/passwd"` | `POST /api/v1/evidence/verify` | **400** | `{"error": "HTTP_400", "detail": "Invalid evidence_id: must match ^[A-Za-z0-9_-]{3,64}$."}` | **PASS** |

---

## 6. Chromium Headless UI & Offline Map QA (`http://127.0.0.1:8000`)

Inspected via headless Chromium browser subagent against live `uvicorn` (note: standalone Python `playwright` package is not installed in the host Python environment; console/page errors and layout bounds were verified via Chromium HUD & DOM inspection):

| Viewport | Console Errors | Page Errors | Failed Requests | External `https://` Requests | Horizontal Overflow | MapLibre Canvas (`canvas.maplibregl-canvas`) | Live Aerial Feed (`<img>`) |
|---|---:|---:|---:|---:|---|---|---|
| `1280×720` | `0` | `0` | `0` (`8/8` HTTP `200`) | `0` | None (`1280px` width, `x = 0`) | Visible, `608.91 × 592.46 px` (`>= 350px`) | Visible, `609.43 × 342.93 px` |
| `1920×1080` | `0` | `0` | `0` (`7×200`, `1×304`) | `0` | None (`1920px` width, `x = 0`) | Visible, `771.66 × 665.60 px` (`>= 350px`) | Visible, `772.17 × 434.51 px` |

---

## 7. Pipeline CPU Throughput (`show_flow_overlay=True`)

- `VisDrone-val-uav0000086_00000_v.avi` (400 frames, `edgefirst-yolov8s-openvino-int8-cpu`, Farneback flow overlay enabled): **26.72 FPS** (`14.971s`).

## 8. Release candidate rehearsal

A fresh local gateway used a temporary SQLite database and evidence directory. The frontend built successfully. The live API verifier passed 10/10 checks, and the preflight passed 6/6. The exercise submitted known test coordinates and verified backend projection. Resetting the demo before the uncalibrated replay cleared the injected pose. Four bundled clips and a separately uploaded MP4 streamed in both modes. Each replay verified an intact bundle and rejected a one-byte change.

| Source | With video (kB/s) | Telemetry only (kB/s) |
|---|---:|---:|
| Surveillance sample 1 | 215.21 | 11.30 |
| Surveillance sample 2 | 203.91 | 11.29 |
| VisDrone court | 1,009.01 | 12.21 |
| VisDrone road | 685.45 | 12.85 |
| Uploaded surveillance MP4 | 215.13 | 11.92 |

All six sealed bundles reverified after restarting the gateway against the same database and vault. The mission after-action report downloaded as a PDF. This was a local rehearsal with test coordinates and prerecorded footage. Live drone calibration, agency dispatch integration and hosted deployment remain unverified. The non-root Docker smoke check is wired into CI. A local Docker runtime was unavailable for this rehearsal.

## 9. Linux container smoke check

Built the current Dockerfile on Docker Engine 28.3.3 in a dedicated WSL 2 Linux distribution. The resulting Linux amd64 image used CPU-only PyTorch wheels. The smoke check passed non-root startup (UID 100), operator-authenticated evidence sealing, upload and replay, and restart with the original named data volume. Verification compared the persisted bundle's SHA-256 to the digest returned by the original seal. CI calls the same script. [Container smoke script](../scripts/smoke_container.sh)
