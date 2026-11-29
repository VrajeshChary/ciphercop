# Throughput and distant-person evaluation

The previous release and the candidate processed the same 1,441 original VisDrone JPEGs using the same archived annotations and scoring rule. FPS includes decode, detection, crowd measurements, privacy blur and drawing. Scoring and network streaming are outside the timer. A match requires one-to-one IoU of at least 0.50. The small group uses source box height under 32 pixels.

| Scene | Frames | CPU FPS | False positives | Precision | Recall | Small and occluded hits |
|---|---:|---:|---:|---:|---:|---:|
| Basketball court | 400 | 13.33 → 18.20 | 3,058 → 3,058 | 83.80% → 83.80% | 79.50% → 79.50% | 632 → 632 of 1,156 |
| Original road | 275 | 14.44 → 14.54 | 1,549 → 1,549 | 67.56% → 67.56% | 58.84% → 58.84% | 98 → 98 of 396 |
| Third crossing | 233 | 9.78 → 9.55 | 3,793 → 3,793 | 65.96% → 65.96% | 79.05% → 79.05% | 7 → 7 of 24 |
| Fourth crossing | 184 | 14.45 → 23.31 | 1,615 → 1,410 | 16.32% → 20.34% | 52.24% → 59.70% | 5 → 8 of 45 |
| Night crossing | 349 | 8.93 → 8.98 | 4,369 → 4,369 | 58.83% → 58.83% | 64.56% → 64.56% | 41 → 41 of 217 |

All annotation-level hit and miss decisions were identical on the court, original road, third crossing and night crossing. The original road kept 1,676 of 3,397 partial-occlusion matches and 98 of 396 small-and-occluded matches. The fourth crossing gained 45 matches overall and removed 205 false positives. It informed the tiny-box calibration, so this is a regression comparison on known scenes.

The candidate uses linear interpolation for previews and anti-aliases reductions of at least 2× with a half-resolution Gaussian pyramid. This changes preview pixels. Detector input and crowd measurements keep their original resize paths. Sharpness uses the same Laplacian variance calculated with OpenCV reductions. Frames dominated by distant people get tighter, taller tiny boxes and a confidence floor on the shortest detections.

[Paired metrics](metrics.json)

## Timing repeat

The court and road were run again in reverse order after Docker and the unit suite had finished. All scores reproduced. Combined FPS divides total frames by total processing time from both passes.

| Scene | Five-scene run | Reverse-order repeat | Combined CPU FPS |
|---|---:|---:|---:|
| Basketball court | 13.33 → 18.20 | 15.96 → 16.29 | **14.53 → 17.19** (+18.3%) |
| Original road | 14.44 → 14.54 | 14.85 → 16.31 | **14.64 → 15.38** (+5.0%) |

CPU FPS varied between passes, particularly on the court. [Reverse-order raw results](timing-repeat.json)

## Reproduce

Prepare the same five sequences as the [previous release benchmark](../visdrone-release/README.md). From the repository root, restore the frozen release sources into a temporary folder:

```powershell
$reportDir = (Resolve-Path 'deliverables/verification/visdrone-throughput').Path
$scratch = Join-Path $env:TEMP ('gs-throughput-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$reportDir/restore-baseline.patch"
$profiles = @("--baseline-version","release","--baseline-source","$scratch/backend/edge_pipeline.py","--baseline-detector","$scratch/backend/aerial_detector.py","--candidate-backend","edgefirst-yolov8s-openvino-int8-cpu")
python -m benchmarks.compare_visdrone @profiles --include-night-crossing --output "$scratch/full"
python -m benchmarks.compare_visdrone @profiles --reverse-order --output "$scratch/repeat"
```
