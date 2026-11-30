# GarudaSense — Product Requirements Document (PRD) & Field Adoption Roadmap

This planning document includes proposed capabilities and legacy feature names. Use [the current demo playbook](JUDGE_QA_AND_STAGE_PITCH.md) for the release behavior and field-test boundaries.

**Program:** CipherCop 2026 · Track 1: AI for Smart Public Safety  
**Target Stakeholders:** Telangana Integrated Command & Control Centre (TGICCC), Hyderabad City Police, TG-QUEST, State FSL  
**Team:** Hacksmiths United (M Vrajesh Chary, M Nithesh, Niteesh Reddy Garlapati, Sardar Jugraj Singh)

---

## 1. Executive Problem & USP Summary

### Problem Statement
Police drone deployments generate high-volume aerial video streams during festivals, rallies, and VIP movements, yet existing command consoles suffer from three operational failures:
1. **Unverified Aerial Facial Recognition:** Standard FRT pipelines attempt face matching on steep-pitch (`> 45°`), motion-blurred, or sub-40px aerial crops, producing false-positive watchlist hits.
2. **Reactive Crowd Monitoring & Bandwidth Fragility:** Operators lack real-time optical-flow turbulence visualization and predictive crowd-crush lead time, while 4G congestion stalls HD video streams.
3. **Weak Evidentiary Chain of Custody:** Ad-hoc screen recordings lack cryptographic tamper proofing under **Bharatiya Sakshya Adhiniyam (BSA), 2023 Section 63(4)** and retain unsealed civilian PII indefinitely without DPDP minimization.

### Unique Selling Propositions (Implemented Capabilities)
| Capability | Implementation Summary | Verified Code Anchor |
|---|---|---|
| **Quality-Gated Aerial Re-ID** | Enforces camera pitch (`<= 45°`), crop size (`>= 40 px`), and Laplacian sharpness (`>= 65.0`) before allowing FRT; falls back to upper/lower 16×8 HSV histogram + cosine appearance matching (`>= 0.72`) and blurs non-target bystanders in RAM. | `backend/edge_pipeline.py` (`evaluate_face_quality_gate`, `extract_appearance_profile`, `compare_appearance`, `blur_non_target_bystanders`) |
| **Crowd-Crush Physics & Predictive ETA** | Runs 3rd-frame Farneback optical flow on `(320, 180)` buffers, renders an 8×6 color-coded density/turbulence grid + motion-vector arrows, and computes linear `d(density)/dt` (`eta_to_crush_sec` to `4.5 p/m²`, capped at `300s`). | `backend/edge_pipeline.py` (`_compute_flow_and_motion`, `render_crowd_flow_overlay`, `compute_crush_countdown`), `LiveAerialFeed.tsx` |
| **NEXTGEN TGERSS (Dial 112) CAP v1.2 Dispatch** | Strictly gated by `OFFICER_CONFIRMED` HITL status (HTTP `409` if unconfirmed). Generates OASIS CAP v1.2 JSON + downloadable `.xml` and assigns the nearest Hyderabad FRV/Two-Wheeler (`FRV-HYD-112-04`, `2W-BLUECOLT-19`, `2W-BLUECOLT-27`) via Haversine distance and urban speed ETA (`35` / `45 km/h`). | `backend/routers/missions.py` (`dispatch_cap_alert`, `download_cap_xml`), `ForensicsDrawer.tsx`, `GeospatialMap.tsx` |
| **Cross-Drone Re-ID Handover** | Extracts an active track's HSV `appearance_profile` from Drone 1, registers `HANDOVER-{to_drone_id}-{track_id}` on Drone 2's watchlist, switches feeds, logs a `DRONE_HANDOVER` event, and shifts the MapLibre UAV marker/FOV to Drone 2's sector. | `backend/routers/missions.py` (`handover_drone_reid`), `ForensicsDrawer.tsx` |
| **GPS Spoofing / Kinematic Guard** | Validates incoming telemetry bounds and implied horizontal speed (`> 45 m/s` jump). On anomaly, holds the last valid homography polygon, sets `telemetry_status: "GPS_ANOMALY_HOLD"`, and emits `GPS_SPOOF_WARNING`. | `backend/homography_gis.py` (`validate_telemetry_kinematics`), `backend/app.py` (`ingest_telemetry_packet`), `TopCommandBar.tsx` |
| **BSA-2023 Sec 63 Merkle Vault & DPDP Auto-Purge** | Seals rolling RAM frame bundles to SQLite + disk with chained SHA-256 digests, generates BSA-63 PDFs and Mission After-Action Report (AAR) PDFs, verifies candidate uploads via multipart SHA-256 hashing, and purges unsealed PII via TTL or on-demand DPDP wipe. | `backend/forensic_vault.py`, `backend/pdf_generator.py`, `backend/routers/forensics.py`, `backend/state.py` (`purge_unsealed_mission_data`) |

---

## 2. Persona & User-Story Matrix

| Persona | User Story | Acceptance Criteria (Verified in Codebase) | Mapped Endpoints & UI Controls |
|---|---|---|---|
| **TGICCC Watch Officer** | Monitor live aerial feeds, review deduplicated alerts, confirm real threats, and dispatch nearest Dial-112 units without alert fatigue. | • Open alerts with identical `(type, key)` within 10s increment `occurrence_count` (`Seen Nx`) rather than duplicating cards.<br>• Unconfirmed alerts cannot dispatch CAP v1.2 (HTTP `409`).<br>• Confirmed alerts compute nearest FRV/2W Haversine distance & ETA, generate downloadable CAP `.xml`, and plot the route line on the map.<br>• Operator can toggle Flow (`F`), Geofence (`G`), 4G Low-BW (`L`), Vision Mode (`V`), Metrics (`M`), and Demo Reset (`R`). | `POST /api/v1/missions/{mission_id}/alerts/{alert_id}/action`<br>`POST /api/v1/alerts/{alert_id}/dispatch_cap`<br>`GET /api/v1/alerts/{alert_id}/cap.xml`<br>`POST /api/v1/media/geofence`, `/flow_overlay`, `/vision_mode`<br>`POST /api/v1/demo/toggle_congestion`, `/reset`<br>UI: `TopCommandBar.tsx`, `ForensicsDrawer.tsx` (`HITL Alerts` tab), `GeospatialMap.tsx` |
| **Field Drone Operator** | Stream high-res aerial video on CPU laptops, maintain situational awareness in low light or 4G congestion, and hand over targets across drones. | • `uav0000086_00000_v` processes at `>= 14 FPS` with flow overlay enabled (`17.92–18.01 FPS` measured on CPU).<br>• Low-light footage (`mean_luma < 75`) triggers `Low-Light` badge and supports `low_light_clahe` / `thermal_lut`.<br>• GPS jumps `> 45 m/s` trigger `GPS_ANOMALY_HOLD` without map corruption.<br>• Clicking `Handover to UAV-02` transfers `appearance_profile` to Drone 2's feed and sector. | `WS /ws/v1/missions/{mission_id}/live`<br>`POST /api/v1/telemetry`<br>`POST /api/v1/media/select`, `/upload`<br>`POST /api/v1/missions/{mission_id}/handover`<br>UI: `LiveAerialFeed.tsx`, `TopCommandBar.tsx`, `ForensicsDrawer.tsx` (`Watchlist & Handover` tab) |
| **Investigating Officer / FSL Certifier** | Seal incident frames into tamper-evident bundles, export court-ready PDFs and Mission AARs, verify uploaded evidence bytes, and enforce DPDP minimization. | • Sealing writes binary bundle + `{evidence_id}_BSA63.pdf` to `vault.storage_dir` with chained SHA-256 ledger.<br>• `POST /api/v1/evidence/verify` hashes uploaded `multipart/form-data` bytes and returns `VERIFIED_INTACT` or `TAMPERING_DETECTED` with both 64-char hex digests.<br>• `GET /api/v1/missions/{mission_id}/aar.pdf` exports chronological HITL/CAP/handover log + Merkle roots + audit SHA-256.<br>• `purge_unsealed` wipes unsealed RAM frames and unconfirmed alerts while preserving sealed BSA-63 records. | `POST /api/v1/evidence/seal/{mission_id}/{evidence_id}`<br>`GET /api/v1/evidence/{evidence_id}/download_pdf`, `/download_clip`<br>`POST /api/v1/evidence/verify`<br>`GET /api/v1/missions/{mission_id}/aar.pdf`<br>`POST /api/v1/missions/{mission_id}/purge_unsealed`<br>UI: `ForensicsDrawer.tsx` (`BSA-2023 Vault & DPDP` tab), `TamperVerificationModal.tsx` |

---

## 3. Non-Functional Requirements (NFRs)

| Category | Target Requirement | Measured / Verified Status |
|---|---|---|
| **CPU Inference & Overlay Throughput** | `>= 14.0 FPS` on VisDrone aerial footage with `show_flow_overlay=True` on standard CPU laptop. | **17.92–18.01 FPS** on `uav0000086_00000_v` (200 frames, `853×480` display, `edgefirst-yolov8s-openvino-int8-cpu`); **14.71 FPS** on `uav0000339_00001_v`. |
| **4G Low-Bandwidth Footprint** | `<= 10.0 kB/s` telemetry-only WebSocket payload. | **3.02–8.19 kB/s** measured across all 4 bundled clips in `tests/verify_video_replay.py`. |
| **Offline-Safe Operation** | Zero external CDN, font, or map tile requests; operates in airplane mode. | Verified: `GeospatialMap.tsx` uses an offline MapLibre background style; no external URLs in `backend/` or `frontend/src/`. |
| **Human-in-the-Loop Safety Gate** | Zero unconfirmed autonomous emergency dispatches or unflagged steep-pitch FRT matches. | `POST /api/v1/alerts/{alert_id}/dispatch_cap` returns HTTP `409` unless `status == "OFFICER_CONFIRMED"`; `evaluate_face_quality_gate` suppresses FRT (`allow_frt: false`) whenever pitch `> 45°`, crop `< 40px`, or blur `< 65.0`. |
| **Automated Verification** | 100% pass across unit, replay, and full-stack cryptographic checks. | **41/41** `pytest` tests passed, **4/4** `verify_video_replay.py` clips passed, **10/10** `verify_full_stack.py` checks passed. |

---

## 4. Post-Hackathon Field Adoption Roadmap

### Phase 1: TGICCC Sandbox Integration (Months 0–3)
- **Live RTSP/ONVIF Bridge:** Connect existing Banjara Hills / Tank Bund patrol drone ground-control stations via RTSP URLs (`POST /api/v1/media/select` already accepts `rtsp://` and `http://` streams) and synchronized MAVLink/NMEA telemetry feeds into `POST /api/v1/telemetry`.
- **Dial-112 / TGERSS Webhook Adapter:** Wire `POST /api/v1/alerts/{alert_id}/dispatch_cap` CAP v1.2 XML output directly to TGICCC's CAD/TGERSS ingestion queue and live AVL (Automatic Vehicle Location) feeds for real-time FRV/Blue Colt coordinates.
- **Hardware Security Module (HSM) Signing:** Upgrade the unsigned local integrity reports (`signature_status: "unsigned"`) in `forensic_vault.py` to PKCS#11 / DSC digital signatures for formal BSA-2023 Section 63(4) Part B certification.

### Phase 2: Mega-Event TG-QUEST Integration (Months 3–6)
- **Multi-Drone Fleet Coordination:** Scale `handover_drone_reid` across 4–8 simultaneous UAV sectors during Ganesh Nimajjanam, Bonalu, and stadium events, using shared sector polygons and calibrated ground-area homography.
- **On-Premise Edge GPU / NPU Acceleration:** Deploy OpenVINO GPU/NPU or TensorRT execution providers alongside the existing CPU INT8 pipeline for multi-stream 4K decoding at 25+ FPS.
- **Operator Role-Based Audit Enforcement:** Enforce strict JWT RBAC separation (`operator`, `supervisor`, `forensic_auditor`) on alert confirmation, CAP dispatch, and DPDP purge actions.

### Phase 3: Statewide CCTNS / ICJS Rollout (Months 6–12)
- **CCTNS / ICJS Evidence Connector:** Push sealed BSA-2023 bundles, Merkle roots, and Mission AAR PDFs into Telangana's Inter-operable Criminal Justice System (ICJS) and State FSL portals.
- **Automated DPDP Retention Governance:** Enforce district-level retention policies (`retention_ttl_hours`) with immutable audit logs of every `purge_unsealed` execution.
- **District Command Replication:** Package GarudaSense as an offline-capable container/appliance for Warangal, Cyberabad, Rachakonda, and Vijayawada Commissionerates.
