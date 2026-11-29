# GarudaSense — CipherCop 2026 (Track 1: AI for Smart Public Safety)

**Team:** Hacksmiths United (`M Vrajesh Chary`, `M Nithesh`, `Niteesh Reddy Garlapati`, `Sardar Jugraj Singh`)

## Overview
GarudaSense is an edge-resilient aerial surveillance, crowd-crush early-warning, geospatial homography, and **Bharatiya Sakshya Adhiniyam (BSA) 2023 Section 63** forensic platform built for modern command centers (such as TGICCC).

### Core Modules Included in This Submission
1. `edge_pipeline.py`: Real-time video & telemetry processor implementing:
   - **Quality-Gated Recognition Cascade:** Suppresses facial matching on low-resolution (<40x40 px) or steep-pitch crops and hands off to appearance/garment Re-ID (`OSNet` / HSV signature).
   - **Crowd-Crush Early Warning:** Computes perspective-calibrated density (persons/m²) and Farneback optical-flow divergence at >=15 FPS.
   - **Privacy-by-Design Edge Blurring:** Gaussian-blurs non-targeted civilian faces in memory.
2. `forensic_vault.py`: Implements a volatile 30-second rolling buffer, chained **SHA-256 Merkle hashing**, **BSA 2023 Section 63 Part A/B certificate generation**, and bit-level tamper verification.
3. `homography_gis.py`: Projects drone camera Field-of-View (FOV) polygons and pedestrian bounding boxes onto RFC 7946 GeoJSON coordinates (calibrated for Hyderabad Tank Bund).
4. `app.py`: FastAPI REST + WebSocket command server with automatic Low-Bandwidth Telemetry Mode (`<10 KB/s`).
5. `sample_hyderabad_telemetry.json`: Sample calibrated flight telemetry for testing.

## Quickstart Instructions
```bash
# 1. Create virtual environment & install dependencies
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Run self-test & forensic verification demo
python forensic_vault.py

# 3. Start the FastAPI Command Gateway
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```
Open `http://localhost:8000/docs` to test the mission authorization, live telemetry, BSA-63 sealing, and tamper-verification endpoints.
