# GarudaSense — Post-Hackathon Adoption & Field-Test Dossier

**System:** GarudaSense Edge-Native Aerial Intelligence & BSA-2023 Forensic Gateway  
**Track:** CipherCop 2026 Track 1 (TGICCC / Hyderabad City Police) · Team Hacksmiths United  

---

## Stage 1 — Evaluation: Scalability & Unit Economics (ISB & IIIT-H Focus)

- **Zero Cloud GPU Cost per Drone:** Runs **100% offline on standard CPU** (`edgefirst-yolov8s-openvino-int8-cpu`) at **17.92 FPS** on `VisDrone-val-uav0000086_00000_v` (`14.71 FPS` on `uav0000339_00001_v`) with 3rd-frame Farneback optical-flow crowd overlay enabled. Eliminates cloud GPU inference egress fees (~₹0 cloud inference opex per flight hour).
- **>99% Backhaul Bandwidth Savings:** 4G Low-Bandwidth Telemetry Mode compresses stream bandwidth from `1,164–1,344 kB/s` down to **`4.16–6.00 kB/s`** (GeoJSON + crowd physics + Quality-Gate metadata), keeping command links alive during mega-event cellular congestion.
- **Horizontal Scaling at TGICCC:**
  - **10 Drones:** `~55–60 kB/s` aggregate Low-BW telemetry (`<0.5 Mbps`); fits on a single 8-core TGICCC edge node or 10 edge laptops.
  - **50 Drones:** `~275–300 kB/s` aggregate Low-BW telemetry (`~2.4 Mbps`); 5× CPU edge workers feeding one centralized FastAPI/SQLite/Vault gateway.
  - **100 Drones:** `~550–600 kB/s` aggregate Low-BW telemetry (`<5 Mbps`); 10× containerized edge nodes (`Dockerfile` / `docker-compose.yml`) behind TGICCC's internal LAN with horizontal SQLite/PostgreSQL sharding.

---

## Stage 2 — Field-Testing Protocol: 30-Day Sandbox (Hyderabad Police / CDTI)

| Week | Operational Test Objective | Built-In Capability & Acceptance Criteria |
|---|---|---|
| **Week 1** | **Live Drone Ingestion & Resilience** | Connect existing TGICCC/DFR drones via `POST /api/v1/media/live_source` (`rtsp://` / ONVIF); verify `3s` timeout fallback (`HTTP 503` revert) and **GPS Spoofing Kinematic Guard** (`>45 m/s` jump → `GPS_ANOMALY_HOLD`). |
| **Week 2** | **Crowd Safety & Night Ops** | Validate 10s alert deduplication (`record_deduplicated_alert`), Predictive Crush Countdown (`d(density)/dt`), Restricted-Zone Geofence dwell alerts, and **Night CLAHE / Thermal LUT** modes during evening bandobast. |
| **Week 3** | **25-Min Battery Swap Continuity** | Execute **Cross-Drone Re-ID Handover** (`POST /api/v1/missions/{id}/handover`) transferring HSV appearance profiles from `UAV-01` to `UAV-02` without losing track continuity. |
| **Week 4** | **HITL Dial-112 & FSL Audit** | Confirm **zero autonomous dispatch** (`HTTP 409` before officer confirmation), emit OASIS CAP v1.2 XML + nearest FRV/2W Haversine route, seal 30s RAM buffer, and audit **BSA-2023 Sec 63(4) PDF** + SHA-256 tamper check with Telangana FSL. |

---

## Stage 3 — Mentoring & v2 Refinement Roadmap (IIIT-H & ISB Partner Guidance)

1. **Jetson Orin Nano TensorRT Quantization:** Export INT8 TensorRT engines for portable field DFR kits (`<15W` power envelope) and add neural OSNet/ArcFace embeddings behind the existing Quality Gate (`>=40×40 px`, `Laplacian >= 65.0`, `pitch >= -45°`), upgrading from the current deterministic 16×8 HSV torso matching (14–18 FPS on CPU).
2. **DEM Ray-Casting Geo-Projection:** Replace planar ground-plane homography (`backend/homography_gis.py`) with Digital Elevation Model (DEM) ray-casting to maintain sub-5m WGS84 accuracy over Hyderabad flyovers, Metro corridors, and sloped terrain.
3. **Multi-Camera Re-ID Calibration:** Calibrate illumination-invariant appearance thresholds across heterogeneous drone gimbals using real TGICCC daytime/nighttime flight recordings.

---

## Stage 4 — National Police Technology Mission Readiness (BPR&D / MHA)

GarudaSense is built exclusively on **open, non-proprietary standards** to guarantee **zero vendor lock-in** across State/UT police forces:

- **Ingestion:** Standard **RTSP / ONVIF** & OpenCV video codecs (no proprietary drone SDK lock-in).
- **Geospatial:** **RFC 7946 GeoJSON** (WGS84 FOV polygons, target pins, FRV routes) + MapLibre GL JS.
- **Emergency Dispatch:** **OASIS CAP v1.2** XML & JSON directly compatible with **NEXTGEN TGERSS / Dial 112**.
- **Digital Forensics:** **Bharatiya Sakshya Adhiniyam (BSA), 2023 Section 63(4)** SHA-256 Merkle sealing + court-ready PDF certificates & Mission AARs.
- **Privacy Compliance:** **DPDP Act** alignment via by-default in-RAM bystander Gaussian blurring and 1-click **Purge Unsealed PII** (`POST /api/v1/missions/{id}/purge_unsealed`).
