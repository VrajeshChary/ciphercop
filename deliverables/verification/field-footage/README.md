# Real aerial footage rehearsal

These MP4s come from public drone recordings. The clips have no synchronized aircraft telemetry or pedestrian labels. The tests measure replay and transport behavior. Reported person boxes are detector output and cannot establish accuracy on these clips.

## Footage

- **Dense daytime crossing.** The 4K MP4 is the source download. The 1080p copy uses the same frame sequence and was downscaled with FFmpeg. [Recording by Usman AbdulrasheedGambo](https://www.pexels.com/video/aerial-view-of-urban-pedestrian-crossing-30935166/)
- **Night street.** The 4K MP4 is the source download. [Recording by K](https://www.pexels.com/video/drone-footage-of-a-crowd-walking-in-the-middle-of-a-street-4553804/)
- **Park walkway.** The 1080p MP4 is a continuous 17-second excerpt beginning 4 seconds into the public recording. It includes moving-camera footage, shadows, sun glare and pedestrians at different distances. [Recording by Neven B](https://www.pexels.com/video/drone-view-of-people-walking-along-paved-pathways-in-a-city-park-15437225/)

## Field findings

- The dense crossing delivered 6.78 FPS at 4K and 7.83 FPS at 1080p on the rehearsal machine. These measurements include JPEG encoding and WebSocket delivery. The older VisDrone 4K replay figure measures a different clip and pipeline timing boundary.
- The default view assigns IDs by detection order when both the watchlist and geofence are inactive. The app still draws trails from those IDs. On the busy crossing, a change in detection order connected boxes on different people, leaving trails across the street. The 1080p downscale kept the same issue. The clip is useful as a stress test and the default trails are unsuitable as evidence of tracking. [4K midpoint](day-crosswalk-4k-frame-209.jpg) · [1080p midpoint](day-crosswalk-1080p-frame-209.jpg)
- The source file and stream APIs correctly reported missing camera position and calibrated crowd density. The footage provides a test of actual image input, while the venue drone and its telemetry still require their own check.

## Completed file replays

The gateway accepted each upload, delivered all source frames in order, and looped back to the first frame. Telemetry-only mode kept sending data with the JPEG field empty. For each clip, the sealed bundle downloaded, its PDF opened as a valid PDF payload, the original bundle passed SHA-256 verification, and a same-length one-byte edit failed at the expected offset.

| Clip | Frames | Delivered FPS | 95th-percentile frame gap |
|---|---:|---:|---:|
| Daytime crossing 4K | 419 | 6.78 | 304 ms |
| Daytime crossing 1080p | 419 | 7.83 | 251 ms |
| Night street 4K | 777 | 5.56 | 374 ms |
| Park walkway 1080p | 510 | 10.26 | 189 ms |

[Crossing and night metrics](upload-metrics.json) · [Park metrics](park-metrics.json)

## RTSP rehearsal

FFmpeg published the 1080p crosswalk recording over a local MediaMTX TCP RTSP server at 23.98 source FPS. GarudaSense accepted it through the same live-source API used by the console and delivered 60 annotated frames at **8.19 FPS**. When the publisher stopped, the gateway delivered eight more messages and the WebSocket closed. The gateway health check still passed. Restarting the publisher and selecting the RTSP URL again restored frames at **8.56 FPS**. Switching to the uploaded file afterwards also worked. The test did not measure camera-to-screen latency. [RTSP event log](rtsp-metrics.json)

## Venue handoff

Use the venue's actual RTSP source first if the drone provides one. Confirm the image advances and that telemetry is available before showing map positions. If video stops, reselect the source after it returns, or switch to the verified park clip and identify it as prerecorded footage.

The park clip also showed misleading trails in default mode. Replaying the same section with **G** (image geofence) enabled switched the detector display to short-term box matching. At the same frame, the long connecting lines were gone. Over the 255-frame check, the largest adjacent trail step was **8 display pixels**. This mode displays a demonstration zone in image coordinates. A dwell badge in this replay indicates time spent in that drawn area. [Default frame](park-walkway-1080p-frame-255.jpg) · [Same frame with geofence enabled](park-walkway-geofence-frame-255.jpg)
