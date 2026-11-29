# GarudaSense — Judge Q&A & Stage Pitch Playbook

---

## 1. The 3-Minute Table-Side Demo Script

**Pre-Flight Setup:** Server running on `http://127.0.0.1:8000` (`python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000`), browser open at `1920×1080` in **offline/airplane mode** (zero external CDN or tile requests).

| Time | Action / Shortcut | What Happens on Screen & What You Say |
|---|---|---|
| **0:00 – 0:25** | Point to **Live Aerial Feed** + **Offline MapLibre Radar** | *"GarudaSense is an edge-native aerial command gateway built for TGiCCC. Every frame runs 100% offline on CPU using OpenVINO INT8 YOLOv8s (`edgefirst-yolov8s-openvino-int8-cpu`), with bystanders Gaussian-blurred in RAM by default and a 100% offline Hyderabad vector basemap showing Hussain Sagar, Tank Bund, and 3 Dial-112 units."* |
| **0:25 – 0:55** | Press **`F`** (Flow Overlay) + **`G`** (Geofence) | *"Pressing `F` turns on the 8×6 Farneback optical-flow turbulence grid and `d(density)/dt` crush-countdown physics. Pressing `G` activates the restricted VIP geofence perimeter, logging dwell-time intrusions with 10-second alert deduplication."* |
| **0:55 – 1:25** | Press **`V`** (Vision Mode) + **`L`** (4G Low-BW) | *"Pressing `V` cycles through RGB, Night CLAHE, and Thermal LUT modes for evening bandobast. Pressing `L` switches to 4G Low-Bandwidth Telemetry Mode, cutting backhaul by >99% (down to `<12 kB/s`) while keeping GeoJSON, crowd physics, and Quality-Gate metadata live."* |
| **1:25 – 2:00** | Open **Watchlist** tab → Click **Cross-Drone Handover** | *"Notice the Quality Gate pill: when aerial crops are `<40×40 px`, blurred (`Laplacian < 65`), or steep-pitch (`>45°`), FRT is suppressed (`FRT Suppressed -> HSV Torso Re-ID`) so the system never hallucinates faces—it uses deterministic 16×8 HSV torso matching instead. Clicking Handover transfers that target's HSV profile from `UAV-01` to `UAV-02` and projects live telemetry onto the map."* |
| **2:00 – 2:40** | **HITL Alerts** tab → **Confirm** → Select **MAOC Chips** → **Dispatch to Dial 112 (CAP v1.2)** | *"Autonomous dispatch is strictly blocked (`HTTP 409`) until an officer confirms. After confirming, we select TGiCCC MAOC agencies (`Police`, `Traffic`, `Medical`, `Fire`, `HYDRAA`)—auto-recommended for `RED_CRUSH_WARNING`—and emit an OASIS CAP v1.2 XML + nearest Haversine FRV/2W route."* |
| **2:40 – 3:00** | **Evidence Vault** tab → **Seal** → **Download BSA-63 PDF** → **Verify Tamper**; Press **`M`** (Metrics) / **`R`** (Reset) | *"Sealing freezes the 30s RAM ring buffer into a SHA-256 Merkle bundle with a court-ready BSA-2023 Section 63(4) PDF certificate—any 1-byte alteration is rejected as `TAMPERING_DETECTED`. Press `M` to show live system metrics and `R` to reset for the next judge."* |

---

## 2. 10 Hardball Jury Q&A Cards

### IIIT-H Computer Vision Questions

1. **Q: Do you actually run ArcFace or OSNet on the drone feed right now?**  
   **A:** No—we removed all neural FRT/OSNet claims from the runtime and run deterministic 16×8 upper/lower HSV torso histograms with L2 cosine and Bhattacharyya similarity (`>= 0.72` threshold) at 14–18 FPS on CPU today. Neural OSNet/ArcFace embeddings are queued for Stage-3 Jetson Orin Nano TensorRT mentoring behind the exact same Quality Gate (`>=40×40 px`, `Laplacian >= 65.0`, `pitch <= 45°`).

2. **Q: Why does your VisDrone precision drop on high-altitude scenes like `uav0000305_00000_v` (`15.75%`–`16.32%`)?**  
   **A:** When aerial targets shrink below ~12 source pixels, single-frame texture disappears and two-wheeler riders overlap with pedestrian classes, which we document openly in `MODEL_CARD_AND_ABLATION.md`. That is exactly why the Quality Gate suppresses `90.99%` of sub-40px crops on `uav0000339_00001_v` from biometric matching rather than emitting false-positive IDs.

3. **Q: How do you maintain real-time FPS on a CPU without a discrete GPU?**  
   **A:** We run `edgefirst-yolov8s-openvino-int8-cpu` at least every third frame and bridge intervening frames with Farneback optical-flow alignment plus normalized patch verification (`backend/aerial_support.py`), caching the 8×6 flow grid every 3rd frame. On Intel Core i5-13450HX CPU, this delivers `17.57–23.35 FPS` on `uav0000086_00000_v` and `13.44–14.74 FPS` on `uav0000339_00001_v`.

### ISB Scalability & Unit Economics Questions

4. **Q: What is the cloud GPU inference cost per drone flight hour?**  
   **A:** Zero—the entire pipeline (INT8 OpenVINO detection, Farneback crowd physics, HSV torso Re-ID, SQLite vault, and FastAPI gateway) runs 100% offline on standard CPU hardware. That eliminates cloud GPU egress and inference fees across 10, 50, or 100 concurrent drone streams.

5. **Q: How does GarudaSense survive 4G cellular congestion during mega-events like Ganesh Nimajjanam or Bonalu?**  
   **A:** Toggling 4G Low-Bandwidth Mode (`L`) drops stream payloads by `>99%` (e.g., from `1,036 kB/s` down to `10.55 kB/s` on `uav0000086_00000_v`, and `4–7 kB/s` in telemetry-only benchmarks). Even at 100 drones, aggregate telemetry stays under `5 Mbps` while full-resolution video remains buffered locally in the 30-second RAM ring buffer for on-demand BSA-2023 sealing.

6. **Q: What happens if a drone swaps batteries every 25 minutes or a live RTSP stream drops?**  
   **A:** Cross-Drone Re-ID Handover (`POST /api/v1/missions/{id}/handover`) transfers the target's HSV appearance profile from `UAV-01` to `UAV-02` in one click without losing track continuity. If an RTSP feed is unreachable, the gateway enforces a 3-second timeout, returns `HTTP 503`, and reverts cleanly to the last working source without crashing the console.

### Hyderabad Police / BPR&D Legal & Field-Use Questions

7. **Q: How do you prevent an AI hallucination from triggering a Dial-112 / FRV dispatch?**  
   **A:** Autonomous dispatch is impossible at the API level: unconfirmed alerts (`PENDING_CONFIRMATION`) are strictly blocked with `HTTP 409` on `POST /api/v1/alerts/{id}/dispatch_cap`. An authenticated officer must explicitly confirm the alert (`OFFICER_CONFIRMED`) before OASIS CAP v1.2 XML and Haversine FRV/BlueColt routing are emitted.

8. **Q: Will evidence sealed by GarudaSense hold up under Bharatiya Sakshya Adhiniyam (BSA), 2023 Section 63(4)?**  
   **A:** Yes—sealing freezes the raw byte stream in `backend/forensic_vault.py`, computes a SHA-256 Merkle root and chained ledger hash persisted in SQLite, and generates a court-ready Section 63(4) PDF certificate. Any 1-byte modification to the sealed file is immediately flagged as `TAMPERING_DETECTED` with the exact altered byte offset via `POST /api/v1/evidence/verify`.

9. **Q: How do you comply with DPDP privacy rules for innocent citizens in public crowds?**  
   **A:** Non-watchlist bystanders receive head/upper-body Gaussian blurring in RAM (`blur_non_target_bystanders`) before frames are ever transmitted or displayed. Additionally, `POST /api/v1/missions/{id}/purge_unsealed` wipes all unsealed volatile ring-buffer frames and unconfirmed alerts in one click while preserving court-sealed BSA-2023 bundles.

10. **Q: What protects the command center against spoofed drone GPS or malicious file uploads?**  
    **A:** A kinematic GPS spoof guard (`>45 m/s` horizontal jump) triggers `GPS_ANOMALY_HOLD` and freezes the last valid GeoJSON polygon instead of corrupting the radar. On uploads, `backend/security.py` enforces magic-byte validation (`HTTP 415`), 10 MB size caps (`HTTP 413`), regex ID sanitization (`HTTP 400`), and `cv2.imdecode` verification (`HTTP 422 CORRUPT_IMAGE`).

---

## 3. 2-Minute Winning Stage Speech (Day 2 · 1 Dec · 16:40)

### The Problem (0:00 – 0:35)
*"Honourable jury, TGICCC officers, and fellow builders—when a crowd surges at Tank Bund or a suspect vanishes during a 25-minute drone battery swap, police command centers face three broken realities: cloud AI stalls when 4G networks congest, steep-angle aerial cameras hallucinate faces on tiny 20-pixel crops, and unsealed video clips get challenged in court. We didn't build another dashboard wrapper. We built **GarudaSense**—an edge-native, offline-first aerial intelligence and BSA-2023 forensic gateway."*

### Live Proof (0:35 – 1:25)
*"Everything we showed at the table runs 100% offline on a standard CPU—zero cloud GPUs, zero external map tiles, and zero failed network requests. Our INT8 OpenVINO YOLOv8s pipeline and Farneback optical-flow engine compute real crowd density and predictive crush countdowns, cutting 4G backhaul by over 99% when bandwidth drops. When a target crop is smaller than 40 pixels, blurred, or shot above 45 degrees, our Quality Gate honestly suppresses facial recognition and switches to deterministic 16×8 HSV torso Re-ID—while blurring innocent bystanders in RAM. And no alert ever reaches Dial-112 autonomously: an officer must confirm it first, triggering coordinated TGiCCC MAOC dispatch across Police, Traffic, Medical, Fire, and HYDRAA via OASIS CAP v1.2 XML, backed by a SHA-256 Merkle-sealed BSA-2023 Section 63(4) PDF certificate verified across 52 automated pytest tests and 10 full-stack audit checks."*

### National Police Technology Mission Adoption (1:25 – 2:00)
*"GarudaSense is built for immediate adoption—not just a hackathon demo. Stage 1 starts at zero cloud inference cost per drone; Stage 2 plugs directly into TGICCC's existing RTSP/ONVIF drones for a 30-day field sandbox; Stage 3 pairs with IIIT-H and ISB mentoring to quantize neural OSNet onto Jetson Orin Nano kits; and Stage 4 scales across State Police forces under BPR&D and the National Police Technology Mission with zero vendor lock-in. Thank you—Jai Hind."*
