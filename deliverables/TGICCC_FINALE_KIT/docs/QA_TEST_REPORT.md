# GarudaSense — QA & Verification Test Report

This report records the November 29 test run. The submission release uses the revised deck and [current demo playbook](JUDGE_QA_AND_STAGE_PITCH.md). Its evidence PDF is an unsigned integrity report.

**Timestamp:** 2026-11-29T15:55:41+05:30
**Test Suites Executed:** `npm run build`, `python -m pytest -v`, `tests/verify_full_stack.py`, `POST /api/v1/demo/reset`, `tests/verify_video_replay.py`, `scripts/preflight_tgiccc.py`, Hostile Input Matrix, Headless Chromium CDP UI/Map QA (`1280×720` & `1920×1080`)
**Overall Verdict:** **PASS** (`60/60` pytest, `10/10` full-stack, `4/4` replay clips, `6/6` preflight, `4/4` hostile rejections, `0` browser console/page/network errors)

---

## 1. Summary PASS / FAIL Matrix

| QA Category | Check | Measured Result | Status |
|---|---|---|---|
| Frontend Build | `tsc -b && vite build` (`frontend/`) | Built in `944ms`, `0` TypeScript/Vite errors (`3` asset files) | **PASS** |
| Automated Suite | `python -m pytest -v` | **60 passed, 0 failed** in `72.81s` (`1` `PytestRemovedIn10Warning` from `anyio`) | **PASS** |
| Live Full-Stack Audit | `python tests/verify_full_stack.py` | **10/10** checks passed | **PASS** |
| State Reset | `POST /api/v1/demo/reset` | HTTP `200` (`status: reset`, `total_frames: 0`, `purged_uploads: 0`) | **PASS** |
| Video Replay & Low-BW | `python tests/verify_video_replay.py` | **4/4** bundled clips passed + SHA-256 tamper checks verified | **PASS** |
| TGICCC Pre-Flight | `python scripts/preflight_tgiccc.py` | **6/6** checks passed in `0.98s` | **PASS** |
| Hostile Input QA | 0-byte `.mp4` upload | HTTP `415` (`HTTP_415`) | **PASS** |
| Hostile Input QA | `.txt` renamed to `.mp4` upload | HTTP `415` (`HTTP_415`) | **PASS** |
| Hostile Input QA | Corrupt JPEG (`\xff\xd8\xff\xe0CORRUPT_JPEG_DATA`) | HTTP `422` (`CORRUPT_IMAGE`) | **PASS** |
| Hostile Input QA | Path-traversal `evidence_id` (`../etc/passwd`, `..%5Cetc%5Cpasswd`) | HTTP `400` (`HTTP_400`) on verify & backslash/dot routes (`404` on `/`) | **PASS** |
| Browser QA (`1280×720`) | Console/page/network errors, overflow, MapLibre canvas | `0` console, `0` page errors, `0` failed net, `1280px` width (`scrollWidth: 1280`), canvas `609 × 586 px` | **PASS** |
| Browser QA (`1920×1080`) | Console/page/network errors, overflow, MapLibre canvas | `0` console, `0` page errors, `0` failed net, `1920px` width (`scrollWidth: 1920`), canvas `772 × 678 px` | **PASS** |

---

## 2. Automated Unit & Integration Matrix (`python -m pytest -v`)

**Result:** **60 passed, 0 failed** in `72.81s`.

| Test File | Scope Covered | Tests | Status |
|---|---|---:|---|
| `tests/test_garudasense.py` | API health (`db_status`, `db_row_counts`), JWT auth, Quality Gate, GIS homography, Farneback turbulence, privacy blur, BSA-2023 vault & PDF layout (`wordWrap`), multipart tamper audit, HSV watchlist Re-ID, flow overlay, CAP v1.2 dispatch/idempotency/XML escaping & `409` guards, strict `AlertActionRequest`/input `422` (`NaN`/bounds/whitespace), geofence dwell & trails, cross-drone handover & reset, FRV/2W Haversine routing, CLAHE/thermal modes, crush ETA, Mission AAR PDF, GPS spoof guard (`>45 m/s`), 10s alert dedup, DPDP purge preservation, SQLite WAL + FK + concurrency + audit log, RTSP `3s` `503` revert, corrupt JPEG `422`, `yaw_deg` + Truth-in-AI labels, HTTP security/cache/`Content-Disposition` headers, FastAPI `lifespan` thread shutdown & upload cleanup, 3× WebSocket clients | 47 | **PASS** |
| `tests/test_motion_supported_people.py` | Motion-aligned people tracking, reset clearing, small-box calibration, patch check, tiled refresh outside scanned region, cached blur kernels | 6 | **PASS** |
| `tests/test_aerial_support.py` | Weak/strong box confirmation rules, 1-to-1 matching, vehicle exclusion | 3 | **PASS** |
| `tests/test_evidence_upload.py` | Independent uploaded byte verification, vault restart persistence, duplicate ID `409` rejection | 2 | **PASS** |
| `tests/test_aerial_cpu.py` | Aerial thresholds & CPU fallback | 1 | **PASS** |
| `tests/test_visdrone_scoring.py` | Duplicate FP scoring & ignore-region exclusion | 1 | **PASS** |

---

## 3. Live Server Video Replay & Low-BW Matrix (`tests/verify_video_replay.py`)

Measured end-to-end over HTTP + live WebSocket against `uvicorn backend.app:app --host 127.0.0.1 --port 8000` immediately after `POST /api/v1/demo/reset` (`HTTP 200`):

| Bundled Video | Video Mode FPS | Video Payload | Low-BW FPS | Low-BW Payload | Sealed Bundle | Verified SHA-256 Prefix | Status |
|---|---:|---:|---:|---:|---:|---|---|
| `surveillance_sample_1.mp4` | 3.12 FPS | 66.70 kB/s | 2.98 FPS | **3.16 kB/s** | 1,275,989 B | `4d989a18...9f7ccf957` | **PASS** |
| `surveillance_sample_2.mp4` | 3.08 FPS | 63.22 kB/s | 3.09 FPS | **3.29 kB/s** | 2,460,863 B | `c20ea0ba...8f9c07a2` | **PASS** |
| `VisDrone-val-uav0000086_00000_v.avi` | 9.11 FPS | 973.00 kB/s | 8.52 FPS | **9.76 kB/s** | 5,481,335 B | `341ab880...c58bbdfe` | **PASS** |
| `VisDrone-val-uav0000339_00001_v.avi` | 9.16 FPS | 573.13 kB/s | 6.98 FPS | **8.03 kB/s** | 7,552,287 B | `c7e83cc1...af3be3681b` | **PASS** |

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
| `..%5Cetc%5Cpasswd` & `.._.._passwd` | `GET /api/v1/evidence/{id}/download_pdf` | **400** | `{"error": "HTTP_400", "detail": "Invalid evidence_id: must match ^[A-Za-z0-9_-]{3,64}$."}` (`..%2Fetc%2Fpasswd` -> `404 Not Found`) | **PASS** |

---

## 6. Chromium Headless UI & Offline Map QA (`http://127.0.0.1:8000`)

Inspected via headless Chromium (`msedge.exe --headless=new --enable-webgl --use-gl=angle --use-angle=swiftshader` over CDP) against live `uvicorn` (note: standalone Python `playwright` package is not installed in the host Python environment; console errors, page errors, network responses, favicons, overflow, and DOM geometry were measured directly via CDP):

| Viewport | Console Errors | Page Errors | Failed Requests | Favicons (`/favicon.svg`, `.ico`) | Horizontal Overflow | MapLibre Canvas (`canvas.maplibregl-canvas`) | Live Aerial Feed (`<img>`) |
|---|---:|---:|---:|---|---|---|---|
| `1280×720` | `0` | `0` | `0` (`30` total HTTP `200` across audit) | `200` / `200` | None (`scrollWidth: 1280`, `clientWidth: 1280`) | Visible, `609 × 586 px` (`>= 350px`) | Visible, `609 × 343 px` (`768 × 432` natural) |
| `1920×1080` | `0` | `0` | `0` (`30` total HTTP `200` across audit) | `200` / `200` | None (`scrollWidth: 1920`, `clientWidth: 1920`) | Visible, `772 × 678 px` (`>= 350px`) | Visible, `772 × 434 px` (`768 × 432` natural) |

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
