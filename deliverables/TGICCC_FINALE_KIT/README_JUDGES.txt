GARUDASENSE — CIPHERCOP 2026 TRACK 1 (TGICCC / HYDERABAD CITY POLICE)
Team Hacksmiths United | Local Aerial Video and Evidence Console

1. 1-CLICK LAUNCH:
   - Windows: Double-click LAUNCH_TGICCC_DEMO.bat (or run: python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000)
   - Linux/macOS: bash launch_tgiccc_demo.sh
   - Console URL: http://127.0.0.1:8000  |  API Docs: http://127.0.0.1:8000/docs

2. DEMO CREDENTIALS (RBAC):
   - Watch Officer: operator / operator123
   - Supervisor:    supervisor / supervisor123
   - FSL Auditor:   forensic_auditor / forensic123

3. TGICCC OPERATOR KEYBOARD SHORTCUTS:
   F = Toggle Crowd Optical-Flow   | G = Toggle Restricted-Zone Geofence
   L = Toggle telemetry only (pauses JPEG delivery)
   V = Cycle Vision (RGB -> CLAHE -> Thermal LUT)
   M = Metrics & Benchmarks Modal  | R = 1-Click Reset Demo  | ? = Shortcut Help

4. VENUE DEMO:
   - Use docs/DRONE_CONNECTION_CHECKLIST.md in the source ZIP for live RTSP and GPS.
   - Local RTSP recovery, two full moving-drone replays and the evidence checks passed.
   - The venue aircraft and its GPS still require an on-site check.
   - The demo displays short-term tracks and clothing appearance. It has no face identity engine.
