# Connect and test the venue drone

## Connect video

1. Extract the current finale source ZIP. On the Windows demo laptop, install the dependencies from `requirements.txt` if needed, then open `LAUNCH_TGICCC_DEMO.bat` from the extracted folder. It runs preflight and opens the console on `http://127.0.0.1:8000`. If an older GarudaSense instance is already running on port 8000, stop it before opening this copy.
2. Ask the aircraft operator for the exact **RTSP or RTSPS URL** from the controller, encoder or local video bridge. Put the laptop and video source on a network that can reach each other. The aircraft model and controller determine how video is published. A controller that only provides RTMP or a proprietary feed needs an RTSP bridge compatible with that controller.
3. In the console's source dropdown, choose **Live RTSP Stream URL…**, paste the operator's URL and click **Connect Stream**. Keep **G** off for the first check.
4. Confirm **LIVE**, an advancing frame sequence and visible movement matching the camera. Have the operator move the camera slightly so you can see the effect in the console. Boxes and trails should follow nearby detections. Compare this against the operator's own view before relying on it.

## Check actual aircraft GPS and gimbal pose

RTSP supplies the video. The drone integration or controller bridge must separately send the latest **measured** aircraft pose to `POST /api/v1/telemetry`. Run the adapter on the demo laptop for the default localhost gateway. The console does not extract GPS or gimbal pose automatically from a video URL.

| Required field | What to send |
|---|---|
| `mission_id` | `M-HYD-2026-01` for this console |
| `frame_seq` | Integer sequence from the bridge |
| `lat`, `lon` | Actual WGS84 latitude and longitude in decimal degrees |
| `alt_m` | Height above the local ground in metres |
| `pitch_deg` | Gimbal pitch in degrees. Downward pitch is negative. |
| `yaw_deg` | Camera heading in degrees clockwise from true north |

If the bridge supplies `timestamp`, use Unix epoch **seconds** and a consistent clock. Omit it if you do not have a reliable source timestamp for the initial check. Use `"targets": []` for the initial GPS check. The gateway uses the latest valid pose. `frame_seq` by itself does not synchronize telemetry to individual video frames.

If the bridge exports a **fresh packet** to `aircraft-pose.json`, send it once from a second PowerShell window and inspect the response.

```powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod -Method Post -Uri "$base/api/v1/telemetry" -ContentType 'application/json' -InFile '.\aircraft-pose.json' |
  Select-Object status, telemetry_status
Start-Sleep -Seconds 1
$frame = Invoke-RestMethod "$base/api/v1/telemetry/latest"
$frame | Select-Object frame_seq, telemetry_source, telemetry_status
$frame.drone | Select-Object lat, lon, alt_m, pitch_deg, yaw_deg
$frame.fov_polygon.geometry.type
```

Look for `ingested`, `NOMINAL`, the measured pose and `Polygon`. Compare the pose with the controller, then confirm the map reacts to fresh readings while the bridge keeps posting. Verify the field-of-view direction against a known landmark. A polygon appearing on screen establishes that the projection ran. Accurate field positions still depend on the camera model, calibration and timing.

## Rehearse recovery

While landed, ask the operator to stop **video publication only** while keeping aircraft control available. Watch for the advancing image to stop and the console to show a stale feed. Restore publication to the same URL. Confirm **LIVE** returns and new frames advance without reconnecting in the UI. The local rehearsal recovered in **3.17–4.20 seconds** after the publisher restarted. Measure the venue setup separately.

If frames do not return, use **Live RTSP Stream URL… → Connect Stream** to select the source again. If the venue feed is unavailable, use the bundled VisDrone court clip or the separately saved moving park flight and identify it as recorded footage.

GarudaSense can display detection tracks and evaluate person-crop quality. The demo has no facial identity engine. The source ZIP includes the rehearsal and measurements in `deliverables/verification/field-flight/README.md`.
