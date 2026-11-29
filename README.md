# GarudaSense

[![GarudaSense CI](https://github.com/VrajeshChary/ciphercop/actions/workflows/ci.yml/badge.svg)](https://github.com/VrajeshChary/ciphercop/actions/workflows/ci.yml)
[![GarudaSense CD](https://github.com/VrajeshChary/ciphercop/actions/workflows/cd.yml/badge.svg)](https://github.com/VrajeshChary/ciphercop/actions/workflows/cd.yml)

CipherCop 2026, Track 1 · Hacksmiths United  
M Vrajesh Chary, M Nithesh, Niteesh Reddy Garlapati, Sardar Jugraj Singh

## Run locally

From the repository root, install Python dependencies with `python -m pip install -r requirements.txt`. In `frontend`, run `npm ci` and `npm run build`. Start the application in one command from the root:

```powershell
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000) or [the API documentation](http://127.0.0.1:8000/docs). The active source directories are `backend/` and `frontend/`, with 1-click offline launchers at root (`LAUNCH_TGICCC_DEMO.bat` for Windows, `launch_tgiccc_demo.sh` for Linux/macOS).

## Repository Layout

```text
.
├── .github/workflows/       # CI & CD (GitHub Actions + GHCR / Railway)
├── backend/                 # FastAPI gateway, OpenVINO CV pipeline, SQLite WAL & BSA-63 vault
├── benchmarks/              # VisDrone benchmarking & CPU export utilities
├── dataset/                 # Forensic calibration & integrity reference pairs
├── deliverables/            # Executive presentation deck & TGICCC USB finale kit
├── docs/                    # Architecture, QA, runbook & OpenAPI (openapi.json) specs
├── frontend/                # React + TypeScript + Vite + offline MapLibre GIS console
├── models/                  # YOLOv8n PyTorch & OpenVINO INT8 models (yolov8n.pt + IR exports)
├── scripts/                 # Preflight check, latency profiler, deck builder & USB packager
├── tests/                   # Automated pytest, full-stack, replay & UI verification suites
├── Dockerfile               # Multi-stage CPU runtime container
├── docker-compose.yml       # Persistent local container composition
├── railway.json             # Railway deployment descriptor
├── requirements.txt         # Pinned Python runtime & test dependencies
├── LAUNCH_TGICCC_DEMO.bat   # Windows 1-click offline launcher
└── launch_tgiccc_demo.sh    # Linux/macOS 1-click offline launcher
```

For the CipherCop presentation, use the [rehearsed stage runbook, updated deck and test evidence](deliverables/verification/presentation-audit/README.md).

## Video replay & Computer Vision

Select a bundled video or upload a clip. OpenCV decodes the selected source. On a supported CPU, high-resolution footage (`>= 960` px) uses `edgefirst-yolov8s-openvino-int8-cpu`, running full detection at least every third frame and optical-flow + normalized patch verification on intervening frames, with VisDrone YOLO11n / YOLOv8n OpenVINO and PyTorch fallbacks.

- **Watchlist appearance matching**: `POST /api/v1/missions/{mission_id}/watchlist` extracts normalized upper/lower 16×8 HSV histograms and a 256-dim L2-normalized feature vector from uploaded crops or color descriptors (`upper_color`, `lower_color`). Live frames compute Bhattacharyya + cosine similarity per tracked ID alongside the per-ID Quality Gate decision (`face_px`, `laplacian_var`, `pitch_deg`, `frt_allowed`, `active_modality`). Deterministic HSV torso matching runs today at 14–18 FPS on CPU; neural OSNet/ArcFace embeddings are queued for Stage-3 Jetson mentoring.
- **Crowd-flow & density overlay**: `show_flow_overlay=True` renders an 8×6 Farneback optical-flow and density grid directly onto processed frames (cyan normal, amber `>= 3.5` persons/m² or moderate turbulence, crimson `>= 4.5` persons/m² or high opposing angular variance) with motion-vector arrows.
- **Privacy & telemetry**: Detected bystanders receive upper-body/head Gaussian blur in RAM. The bundled videos have no synchronized camera telemetry or ground-area calibration, so geographic location and physical crowd density report as unavailable unless telemetry is supplied via `POST /api/v1/telemetry`.

### VisDrone release benchmark

The [eleven-clip replay throughput report](deliverables/verification/visdrone-fast-4k/README.md) records the current timings and annotation outcomes. The [decoder stability and track recovery report](deliverables/verification/visdrone-stable-4k/README.md) documents the earlier decoder fix and the five recovered track 26 frames.

The paired VisDrone benchmarks report precision, recall, CPU throughput and results for small and occluded people. [Replay throughput and visible-person recovery](deliverables/verification/visdrone-replay-recovery/README.md) · [4K occlusion and a held-out night intersection](deliverables/verification/visdrone-occlusion-throughput/README.md) · [4K second-half recall and an unseen roundabout](deliverables/verification/visdrone-heartbeat-release/README.md) · [4K detail and night throughput](deliverables/verification/visdrone-uhd-detail/README.md) · [4K person recovery and night throughput](deliverables/verification/visdrone-uhd-recovery/README.md) · [Intersection false-positive evaluation](deliverables/verification/visdrone-intersection-precision/README.md) · [Distant-person false-positive evaluation](deliverables/verification/visdrone-crossing-precision/README.md) · [Preview throughput and distant-person precision](deliverables/verification/visdrone-refinement/README.md) · [Previous throughput benchmark](deliverables/verification/visdrone-throughput/README.md) · [Release benchmark](deliverables/verification/visdrone-release/README.md)

## Evidence Vault

Select **Seal** (`POST /api/v1/evidence/seal/{mission_id}/{evidence_id}`) to persist the rolling processed-frame bundle and its `BSA-2023 Section 63(4)` PDF certificate (`{evidence_id}_BSA63.pdf`) to disk. Download the sealed bundle via `GET /api/v1/evidence/{evidence_id}/download_clip` (or `/bundle`) and the PDF via `GET /api/v1/evidence/{evidence_id}/download_pdf`. Upload any candidate file to `POST /api/v1/evidence/verify` (`multipart/form-data`) to compute its SHA-256 digest and compare it against the sealed record (`VERIFIED_INTACT` or `TAMPERING_DETECTED`).

## Verify

- `python -m pytest -v` (**72 passed, 0 failed**)
- With the server running: `python tests/verify_video_replay.py` and `python tests/verify_full_stack.py` (10/10 checks). Set `GARUDASENSE_EVIDENCE_DIR` before starting the server to isolate a verification run.
