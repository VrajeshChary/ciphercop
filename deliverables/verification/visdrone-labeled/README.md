# Labeled aerial replay benchmark

GarudaSense uses YOLOv8n with confidence 0.25 for both configurations. The baseline resizes the long edge to 480 pixels. The updated default uses 960 when the source long edge is at least 960 pixels. This sequence is 1344 × 756. The benchmark ran on an Intel Core i5-13450HX with PyTorch 2.10.0 CPU, Ultralytics 8.4.21 and OpenCV 4.13.0.

## Footage and split

The 464 JPEGs and matching MOT annotations are from validation sequence `uav0000086_00000_v`. Frames 1, 5, 9, …, 61 were used for resolution selection. The held-out score covers every frame from 65 through 464. Some of the same people and scenery appear across both periods. [VisDrone dataset](https://github.com/VisDrone/VisDrone-Dataset) · [Pinned dataset mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-val/VisDrone2019-MOT-val)

The AVI in the dashboard contains the original JPEG frames in order, packaged at 12 FPS for replay. That playback rate is independent of benchmark throughput.

## Reading the results

The target class combines the scored pedestrian and people annotations. Detections are matched in descending confidence order, one to one, at intersection-over-union ≥ 0.50. Unmatched detections overlapping an ignored region by at least half their predicted area are excluded. `metrics.json` contains pooled true positives, false positives, misses, precision, recall, F1 and processing FPS at this operating point. `labeled-people.csv` lists every scored person-box, its anonymous dataset track ID and a hit flag for each configuration. `track-summary.csv` groups these appearances by ID. A zero indicates no qualifying match, which can also happen when a predicted box is poorly localized.

Timing covers reading the frame, inference, optical flow, crop measurements, blurring and drawing. Both models are warmed before timing, and their execution order alternates every 16 frames. Scoring, model loading, dashboard JPEG encoding and network transfer are excluded.

## Reproduce

From the repository root, with FFmpeg and the project dependencies installed, run these PowerShell commands. The extraction step copies compressed JPEG packets from the replay.

```powershell
$frames = Join-Path $env:TEMP 'GarudaSense-VisDrone-reproduction'
New-Item -Force -ItemType Directory -Path $frames | Out-Null
ffmpeg -v error -n -i 'backend/media/VisDrone-val-uav0000086_00000_v.avi' -c:v copy -start_number 1 "$frames/%07d.jpg"
Copy-Item 'deliverables/verification/visdrone-labeled/annotations.txt' $frames
python -m benchmarks.visdrone $frames --tune
python -m benchmarks.visdrone $frames --output "$frames/results"
```
