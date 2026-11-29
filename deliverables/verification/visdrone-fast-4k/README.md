# Full-clip 4K replay throughput

Two parts of the UHD replay now overlap work already required by the pipeline. The reader prepares the detector's tracking raster while the previous frame is being processed. On a tiled detection pass, the existing preview worker measures motion against the current frame while OpenVINO runs the tiles. The detector applies the motion result only after tile processing finishes. The stabilized weighted-distance decoder, tile crops, acceptance thresholds and patch checks retain their previous behavior.

The test set is the same eleven VisDrone sequences and **2,887 labeled frames per version** as the [preceding report](../visdrone-stable-4k/README.md). Precision and recall use one-to-one matching at IoU ≥ 0.50 and the same ignored-region rules. The replay clock covers decoded frames through detection, optical flow, privacy masking and drawing. It excludes JPEG encoding and network delivery.

## Eleven-clip results

Every per-annotation hit and false-positive count reproduced the frozen release. Accuracy values below apply to both versions. Each pair ran sequentially on the same Windows Core i5-13450HX host using the EdgeFirst OpenVINO INT8 CPU detector.

| Clip | Frames | Precision | Recall | False positives | Replay FPS before → after |
|---|---:|---:|---:|---:|---:|
| Basketball court | 400 | 83.80% | 79.50% | 3,058 | 17.05 → 17.62 |
| Original road | 275 | 67.56% | 58.84% | 1,549 | 22.78 → 19.72 |
| Third crossing | 233 | 65.96% | 79.05% | 3,793 | 12.47 → 12.53 |
| Fourth crossing | 184 | 29.18% | 65.17% | 954 | 13.64 → 17.15 |
| Night crossing | 349 | 58.83% | 64.56% | 4,369 | 10.33 → 11.12 |
| Intersection | 300 | 11.58% | 70.80% | 3,705 | 14.58 → 21.52 |
| 4K crossing | 600 | 52.95% | 38.66% | 415 | 11.71 → 11.84 |
| Test-dev overpass | 146 | 39.78% | 78.18% | 4,202 | 11.72 → 11.11 |
| Test-dev roundabout | 160 | 46.09% | 31.83% | 248 | 22.13 → 22.29 |
| Test-dev night intersection | 120 | 51.57% | 69.40% | 1,510 | 16.94 → 12.08 |
| Test-dev avenue | 120 | 58.55% | 12.99% | 206 | 27.64 → 29.63 |

The 4K run reproduced 467 true positives, 415 false positives and 741 misses. Track 26 retained **18/155** unoccluded and **0/145** heavily occluded matches. All five previously recovered frames (473, 499–501 and 521) remained matched. [Full metrics](metrics.json) · [4K per-annotation results](uav0000268_05773_v/labeled-people.csv)

## Reproduce

The frozen baseline is the implementation at commit `59e1e22`. The patch and checksum registration restore the exact files even when checkout line endings differ. The locally cached JPEGs and original annotation files are required.

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-fast-4k').Path
$frozen = Join-Path $env:LOCALAPPDATA ('gs-fast-4k-baseline-' + [guid]::NewGuid())
New-Item -ItemType Directory "$frozen/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$frozen/backend"
git -C $frozen apply --no-index --ignore-space-change "$report/restore-baseline.patch"
python -m benchmarks.compare_visdrone --baseline-version stable-4k --baseline-source "$frozen/backend/edge_pipeline.py" --baseline-detector "$frozen/backend/aerial_detector.py" --include-testdev-avenue --candidate-backend edgefirst-yolov8s-openvino-int8-cpu --cache "$env:LOCALAPPDATA/GarudaSense/verification-heartbeat/cache" --output "$frozen/paired"
```
