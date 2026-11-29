# GarudaSense Model Card & Ablation Study

**Model / Pipeline:** `edgefirst-yolov8s-openvino-int8-cpu` (INT8 OpenVINO on CPU) + Motion-Supported Pedestrian Verification + Farneback Optical-Flow Crowd Physics + Quality-Gated FRT/Re-ID  
**Evaluation Hardware:** Intel Core i5-13450HX CPU (100% offline, zero cloud GPU)  
**Reproducible Script:** [`scripts/run_ablation.py`](../scripts/run_ablation.py)

---

## 1. Automated Ablation Results (`scripts/run_ablation.py`, 150 Frames / Clip)

Executed directly against `RealVideoCVPipeline` and `evaluate_face_quality_gate` at `pitch_deg = -35.0°`:

### 1.1 Quality-Gate FRT Suppression vs. Pass Rate

| VisDrone Sequence | Total Crops Evaluated | Suppressed by Quality Gate (`<40×40 px` / Blur / Pitch) | Passed to FRT / Re-ID | Suppression Rate |
|---|---:|---:|---:|---:|
| `VisDrone-val-uav0000086_00000_v.avi` | 5,343 | 3,392 (`small_crop`) | 1,951 | **63.48%** |
| `VisDrone-val-uav0000339_00001_v.avi` | 3,020 | 2,748 (`small_crop`) | 272 | **90.99%** |

> **Why this matters:** On high-altitude crossing footage (`uav0000339_00001_v`), **90.99%** of aerial person crops are smaller than the `40×40 px` biometric threshold. Rather than hallucinating low-resolution facial matches, the Quality Gate suppresses FRT (`FRT Suppressed -> HSV Torso Re-ID`) and falls back cleanly to **Person Detection + deterministic 16×8 HSV Torso Re-ID** (running today at 14–18 FPS on CPU; neural OSNet/ArcFace embeddings are queued for Stage-3 Jetson mentoring).

### 1.2 CPU Throughput & 4G Low-Bandwidth Reduction

| VisDrone Sequence | FPS (`show_flow_overlay=False`) | FPS (`show_flow_overlay=True`, 3rd-frame cache) | Full HD Payload | 4G Low-BW Telemetry-Only | Bandwidth Reduction |
|---|---:|---:|---:|---:|---:|
| `VisDrone-val-uav0000086_00000_v.avi` | 12.50 FPS *(cold pass)* | **23.35 FPS** | 1,371.78 kB/s | **6.79 kB/s** | **-99.50%** |
| `VisDrone-val-uav0000339_00001_v.avi` | 13.03 FPS *(cold pass)* | **13.44 FPS** | 947.12 kB/s | **7.09 kB/s** | **-99.25%** |

*(Note: The `show_flow_overlay=False` pass includes OpenVINO runtime warm-up, per-crop Quality Gate evaluation, and JPEG/JSON serialization inside the timed loop; steady-state `show_flow_overlay=True` with 3rd-frame Farneback caching reaches **23.35 FPS** on `uav0000086_00000_v` and **13.44–14.71 FPS** on `uav0000339_00001_v`.)*

---

## 2. Four-Scene VisDrone2019-MOT-val Detection Benchmark

Evaluated at `IoU >= 0.50` against ground-truth human classes with VisDrone ignore-region exclusion (`deliverables/verification/visdrone-small-crossings/final-metrics.json`):

| Scene ID | Scenario Description | Precision | Overall Recall | Small & Occluded Recall |
|---|---|---:|---:|---:|
| `uav0000086_00000_v` | Basketball court (medium-altitude dense activity) | **83.73%** | **79.53%** | 54.67% |
| `uav0000339_00001_v` | Urban road crossing (calibration sequence) | **67.43%** | **58.84%** | 24.75% |
| `uav0000137_00458_v` | Held-out urban crossing (reserved test sequence) | **65.81%** | **79.11%** | 29.17% |
| `uav0000305_00000_v` | High-altitude tiny crowd (`<12 px` targets) | **15.75%** | **52.90%** | 11.11% |

---

## 3. Honest Failure-Mode & Error Analysis

1. **Cyclists & Motorcyclists Confusion (`uav0000137_00458_v`, `uav0000339_00001_v`)**:
   - Top-down/oblique riders on two-wheelers share overlapping COCO/VisDrone person-vs.-bicycle/motorcycle bounding boxes, accounting for false positives at busy intersections.
2. **Sub-12px Extreme-Altitude Targets (`uav0000305_00000_v`)**:
   - When targets shrink below ~12 source pixels, signal-to-noise drops sharply (Precision `15.75%`), and 2-frame motion confirmation cannot recover targets lacking persistent pixel texture. In deployment, minimum operational altitude/GSD envelopes and Quality-Gate suppression prevent downstream false alerts.
3. **Steep Gimbal Pitch (`> 45°` nadir) & Motion Blur (`Laplacian var < 65.0`)**:
   - Deliberately gated out of FRT (`frt_allowed=False`) to eliminate high-false-match biometric risk.

---

## 4. Privacy, Legal & Ethical Safeguards

- **By-Default Bystander Blurring**: Non-watchlist individuals are Gaussian-blurred in the live stream (`blur_non_target_bystanders`) before transmission.
- **No Unconfirmed Autonomous Dispatch**: Every alert enters `PENDING_CONFIRMATION` and requires explicit officer confirmation (`OFFICER_CONFIRMED`) before OASIS CAP v1.2 Dial-112 dispatch (`HTTP 409` enforced otherwise).
- **DPDP Data Minimization**: `POST /api/v1/missions/{mission_id}/purge_unsealed` wipes unsealed volatile frames and unconfirmed alerts while preserving court-sealed BSA-2023 Section 63(4) bundles.
