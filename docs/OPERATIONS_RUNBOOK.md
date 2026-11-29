# GarudaSense — Field Operations & Maintenance Runbook

**System:** GarudaSense Tactical Command Gateway (`backend.app:app`)  
**Default URL:** `http://127.0.0.1:8000` (Swagger API Docs: `http://127.0.0.1:8000/docs`)

---

## 1. One-Command Offline Startup

### Windows (Patrol Laptop)
From `d:\Hacksmiths United\CipherCop`:
```powershell
.\LAUNCH_TGICCC_DEMO.bat
```
Or directly:
```powershell
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

### Linux / macOS / Docker
```bash
bash launch_tgiccc_demo.sh
# or via Docker Compose:
docker compose up -d --build
```

Use a dedicated data volume for each pilot environment. Keep the bundled media read-only and allow the non-root gateway to write to the upload, audit log and data directories. The CI container smoke check uploads a bundled clip, seals a bundle, restarts the image and verifies the bundle's SHA-256 with the same data volume. A passing workflow for an earlier commit does not validate a newer local image.

To run the same smoke check locally from Bash with Docker, curl and Python 3 available:

```bash
docker build -t garudasense:ci .
bash scripts/smoke_container.sh garudasense:ci
```

---

## 2. Health & Observability Endpoints

- **Readiness Probe:** `GET http://127.0.0.1:8000/healthz`  
  Returns `status`, `cv_detector_backend` (`edgefirst-yolov8s-openvino-int8-cpu` on supported Intel CPUs), `uptime_seconds`, `active_ws_clients`, and `sqlite_status`.
- **System Metrics:** `GET http://127.0.0.1:8000/api/v1/system/metrics`  
  Returns live `pipeline_fps`, `ram_buffer_frames` / `ram_buffer_utilization_pct`, `evidence_storage_bytes`, `sqlite_status`, and `last_error_utc`.

---

## 3. Troubleshooting Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| **Port 8000 already in use** | A previous `uvicorn` instance is still running. | Find & stop the process on Windows: `Get-NetTCPConnection -LocalPort 8000 \| Select-Object OwningProcess` then `Stop-Process -Id <PID> -Force`. On Linux: `lsof -ti:8000 \| xargs kill -9`. |
| **Video codec / upload rejected (HTTP 422)** | Corrupt MP4 or unsupported container codec. | Re-encode to H.264 MP4 (`ffmpeg -i input.mov -c:v libx264 -pix_fmt yuv420p out.mp4`) and re-upload. The previous active feed remains intact. |
| **Stale alerts or watchlist between jury demos** | Previous demo session data in RAM/SQLite. | Press **`R`** in the UI, click **Reset (R)** in the top bar, or call `POST http://127.0.0.1:8000/api/v1/demo/reset`. |
| **Low-Light / dark aerial footage** | Nighttime or shadowed scene (`mean_luma < 75`). | Press **`V`** to cycle Vision Mode to `CLAHE` or `Thermal`. |

---

## 4. Backup & Restore (`garudasense.db` & `evidence_storage/`)

- **Persistent State Locations:**
  - SQLite mission/HITL/sealed index: `backend/garudasense.db` (override with `GARUDASENSE_DB_PATH`).
  - Sealed binary bundles, manifests, & BSA-63 PDFs: `backend/evidence_storage/` (override with `GARUDASENSE_EVIDENCE_DIR`).
- **Backup Procedure:**
  1. Stop `uvicorn` cleanly (`Ctrl+C`) to flush SQLite WAL/locks.
  2. Copy `backend/garudasense.db` and `backend/evidence_storage/` to encrypted external media.
- **Restore Procedure:**
  1. Place the backed-up `garudasense.db` and `evidence_storage/` into `backend/` (or point `GARUDASENSE_DB_PATH` / `GARUDASENSE_EVIDENCE_DIR` to them).
  2. Start the server and run `POST /api/v1/evidence/{evidence_id}/verify-original` to confirm SHA-256 disk integrity.

---

## 5. Audit Log Inspection

Structured rotating logs are written to `backend/logs/garudasense.log` (5 MB max per file, 3 rotated backups):
- `AUTH_LOGIN` — Operator/Supervisor/Auditor JWT logins
- `HITL_ACTION` — Officer `CONFIRM` / `DISMISS` decisions
- `CAP_DISPATCH` — Dial-112 CAP v1.2 dispatches & assigned FRV/2W units
- `EVIDENCE_SEAL` — BSA-2023 seals with frame count & SHA-256 digest

Tail the latest entries in PowerShell:
```powershell
Get-Content backend\logs\garudasense.log -Tail 50 -Wait
```
