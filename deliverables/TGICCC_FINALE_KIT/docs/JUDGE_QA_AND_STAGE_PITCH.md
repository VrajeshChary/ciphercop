# GarudaSense — Judge Q&A & Stage Pitch Playbook

---

## 1. The 3-Minute Table-Side Demo Script

**Preflight** — Start the packaged launcher and open `http://127.0.0.1:8000`. Select the bundled VisDrone court clip for the offline demonstration. For live RTSP, keep the local aircraft network connected and follow `DRONE_CONNECTION_CHECKLIST.md` for the separate GPS feed.

| Time | Action / Shortcut | What Happens on Screen & What You Say |
|---|---|---|
| **0:00 – 0:25** | Show **Live Aerial Feed** and the offline Hyderabad map | *"This is a prerecorded VisDrone clip running locally on the gateway CPU. The dashboard identifies the detector processing the current frame. The markers on the Hyderabad map are demo responder units."* |
| **0:25 – 0:55** | Toggle **`F`** (Flow Overlay) and **`G`** (Geofence) | *"The overlay shows image motion. The geofence records image-space dwell. The short trails follow detections across frames."* |
| **0:55 – 1:25** | Toggle **`V`** (Vision Mode) and **`L`** (Telemetry Only) | *"The vision modes include RGB, CLAHE and a thermal color palette. Telemetry-only mode pauses JPEG delivery. Press L again to restore video."* |
| **1:25 – 2:00** | Show the quality gate and explain live pose | *"The quality gate checks crop size, sharpness and camera pitch. Watchlist comparison uses clothing color. Live position and camera orientation arrive separately from RTSP video."* |
| **2:00 – 2:40** | Show an alert and CAP export after officer confirmation | *"The local CAP export requires officer confirmation. The map uses demo responders and a straight-line distance estimate. Agency integration is part of the proposed pilot."* |
| **2:40 – 3:00** | Seal evidence, download the PDF and verify a candidate | *"The app computes SHA-256 on the uploaded file. The intact file matches and the one-byte edit fails verification. The downloaded PDF is an unsigned integrity report."* |

---

## 2. 10 Hardball Jury Q&A Cards

### IIIT-H Computer Vision Questions

1. **Q: Do you actually run ArcFace or OSNet on the drone feed right now?**  
   **A:** The prototype has no face identity engine. Watchlist entries can supply clothing-color references. Short-lived track IDs represent frame-to-frame box associations.

2. **Q: How well does the detector handle difficult scenes?**
   **A:** The 11-scene report shows 29.18% precision and 65.17% recall on the fourth crossing. The 4K crossing reached 52.95% precision and 38.66% recall. Small and occluded people remain difficult. The model derives from upstream EdgeFirst VisDrone YOLOv8s and was quantized locally.

3. **Q: How do you maintain real-time FPS on a CPU without a discrete GPU?**  
   **A:** The EdgeFirst YOLOv8s model runs on CPU. Sparse optical flow and patch checks verify detections between full passes. The dense crowd-flow overlay refreshes every third frame. Report scene-specific FPS from the release benchmark.

### ISB Scalability & Unit Economics Questions

4. **Q: What is the cloud GPU inference cost per drone flight hour?**  
   **A:** The single-feed reference pipeline runs on the gateway CPU. Capacity and cost for a fleet depend on the host, feed resolution and workload.

5. **Q: How does GarudaSense survive 4G cellular congestion during mega-events like Ganesh Nimajjanam or Bonalu?**  
   **A:** The recorded park flight averaged 75.76 kB per WebSocket message with JPEG and 1.18 kB with telemetry only. These are local application measurements. The team still needs to measure cellular performance and fleet capacity in a field pilot.

6. **Q: What happens if a drone swaps batteries every 25 minutes or a live RTSP stream drops?**  
   **A:** The feed moves from live to delayed and stale as frames stop arriving. The gateway retries the same RTSP URL. In the local publisher test, frames returned on the same WebSocket without reselecting the feed. Cross-aircraft track continuity remains unverified.

### Hyderabad Police / BPR&D Legal & Field-Use Questions

7. **Q: How do you prevent an AI hallucination from triggering a Dial-112 / FRV dispatch?**  
   **A:** The local CAP endpoint returns `HTTP 409` for unconfirmed alerts. After officer confirmation the prototype generates CAP and a route to a demo responder. A live agency endpoint would require a separate integration.

8. **Q: Will evidence sealed by GarudaSense hold up under Bharatiya Sakshya Adhiniyam (BSA), 2023 Section 63(4)?**  
   **A:** Verification compares the exact uploaded bytes to the sealed SHA-256 digest. The PDF is an unsigned integrity report. Legal acceptance depends on the actual evidence-handling process and authorized sign-off.

9. **Q: How do you comply with DPDP privacy rules for innocent citizens in public crowds?**  
   **A:** The app can blur detected bystanders before transmitting frames and purge unsealed mission data. Missed detections can leave people visible. Field use needs its own privacy and retention review.

10. **Q: What protects the command center against spoofed drone GPS or malicious file uploads?**  
    **A:** The gateway holds the last valid pose after an implausible jump and accepts the next valid sample. Media upload validates the container and checks whether OpenCV can decode a frame. These checks cover the tested failure cases.

---

## 3. Two-minute stage speech

### The Problem (0:00 – 0:35)
*"When a drone feed stalls, analysts need to see how old the picture is. When the camera moves and people disappear behind obstacles, they need to see where detection fails. GarudaSense gives operators a local console for aerial video, telemetry and evidence verification."*

### Live Proof (0:35 – 1:25)
*"GarudaSense processes the demo footage on a local CPU and serves its Hyderabad basemap locally. Watch how the console follows a clip, measures motion and seals the processed video. I can upload the intact bundle, then change one byte and show that verification rejects it. The dispatch demo exports CAP after officer confirmation. Live agency routing and drone calibration belong in the field pilot."*

### National Police Technology Mission Adoption (1:25 – 2:00)
*"For the pilot we’re asking for paired drone video and pose, a calibrated test area and an operator to review alerts. That will let us measure map accuracy, reconnect behavior and dispatch workflow with real equipment."*
