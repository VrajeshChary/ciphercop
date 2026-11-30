# Moving-drone flight rehearsal

The gateway now matches overlapping person boxes between consecutive frames in the default view. When a box disappears or cannot be matched, its trail ends. The labels show short-term track IDs. They can change as a person leaves view, has a poor detection or passes behind an obstacle.

An open RTSP source now retries after end-of-stream or a read timeout. Retries use the same URL and maintain the WebSocket connection during the interruption. Closing the pipeline or selecting a different source clears the pending retry.

## Recorded flights

- The **45-second 1080p park flight** is the complete source file. The camera translates over the paths and changes its view of the people and trees across the clip. The local rehearsal file is `footage/full-moving-park-flight.mp4`. [Source by Neven B](https://www.pexels.com/video/drone-view-of-people-walking-along-paved-pathways-in-a-city-park-15437225/)
- The **27-second street flight** is the complete downloaded MP4. Its video stream decoded at **1280 × 720**. The drone follows a bus past storefronts at an angle. The local rehearsal file is `footage/urban-bus-flight.mp4`. [Source by Miguel Martinez](https://www.pexels.com/video/a-drone-footage-of-moving-bus-and-people-walking-on-the-street-8564511/) · [Camera position changes](bus-flight-camera-motion.jpg)

The rehearsal MP4s are stored separately from the submission source ZIP. The bundled replay files are under `backend/media/`.

Neither video carried a synchronized GPS or gimbal stream. The files have no pedestrian ground truth, so these results measure delivery and functional behavior. The reported FPS includes encoding and local WebSocket delivery.

| Full file | Frames | Delivered FPS | 95th-percentile frame gap | Longest gap |
|---|---:|---:|---:|---:|
| Park flight | 1,353 | 9.04 | 238 ms | 454 ms |
| Street flight | 799 | 6.27 | 381 ms | 7.24 s |

Both clips uploaded, delivered every source frame in order and looped to the start with geofence disabled. Both passed telemetry-only mode, evidence download and one-byte tamper verification. The park flight was smoother in this run. [Raw output and file hashes](upload-metrics.json)

## Default trails

Both versions processed the same 255-frame park excerpt with geofence and the watchlist inactive. Detected box counts matched on every frame. The largest adjacent trail step fell from **815.88 to 8.94 display pixels**. The 99th percentile fell from **742.22 to 2.24 pixels**. [Before](park-trails-before-frame-255.jpg) · [After](park-trails-after-frame-255.jpg) · [Trail metrics](trails-metrics.json)

## RTSP disconnect and recovery

The moving street footage was sent over TCP RTSP with FFmpeg and MediaMTX. The gateway received a 29.97 FPS H.264 source and delivered **7.38 annotated FPS** to the WebSocket before the cut. After stopping the publisher, the final implementation delivered one queued message, then received no frames during a five-second check. The gateway stayed healthy. After restarting the publisher, the **same WebSocket** received a fresh frame in **3.17 seconds**, with no source change or user action.

The earlier FIFO run delivered 22 messages after the cut. The final live queue keeps the newest decoded frame and drops queued older frames when the gateway falls behind. The relay still reported slow-reader events at this source rate. These tests measured recovery and delivered FPS. They did not measure camera-to-screen latency. [Final RTSP metrics](live-metrics.json) · [Earlier FIFO run](live-fifo-metrics.json)

An additional 8 FPS publisher run recovered automatically in **4.20 seconds** with zero messages after the cut. It delivered only **3.05 annotated FPS** before the cut, so lowering the configured source rate did not improve delivered FPS in this rehearsal. [8 FPS source test](live-paced-metrics.json)

## Drone and face features

GarudaSense takes video from an RTSP source and accepts telemetry separately at `POST /api/v1/telemetry`. The supplied position, altitude, pitch, yaw and normalized points drive the WGS84 field-of-view and point projection. The API rejects implausible jumps and holds the last valid pose. Verify timing, calibration, coordinate conventions and telemetry availability with the venue aircraft.

The implementation checks person-crop size, sharpness and gimbal pitch. It supports clothing-color appearance comparison when a watchlist entry is present. The runtime has no face identity engine, and this rehearsal does not establish biometric identification or field geolocation accuracy.

In the local RTSP test, explicit test pose and point inputs produced a closed WGS84 polygon and a projected point on the video socket. An implausible GPS jump held the previous pose. The next valid packet restored normal telemetry. A supplied 58° downward pitch suppressed the face quality gate. The source MP4s contain video only.

The final Python suite passed **76 tests**. [Test output](pytest.log)
