# Preview throughput and distant-person precision

The two configurations processed the same five annotated VisDrone scenes, totaling 1,441 frames per pass. Both profiles ran twice in opposite orders. Combined FPS divides the total frame count by total processing time. Processing includes decode, detection, crowd analysis, preview resizing, privacy masking and drawing. It excludes metric scoring and network streaming. One-to-one IoU matching uses the same 0.50 threshold, ignored regions and human classes as the preceding report. Small people have annotations under 32 source pixels tall. A labeled appearance is one annotation in one frame.

| Scene | Frames | Combined CPU FPS | False positives | Precision | Recall | Small and occluded hits |
|---|---:|---:|---:|---:|---:|---:|
| Basketball court | 400 | 13.35 → 15.33 | 3,058 → 3,058 | 83.80% → 83.80% | 79.50% → 79.50% | 632 → 632 of 1,156 |
| Original road | 275 | 13.07 → 14.51 | 1,549 → 1,549 | 67.56% → 67.56% | 58.84% → 58.84% | 98 → 98 of 396 |
| Third crossing | 233 | 9.03 → 10.32 | 3,793 → 3,793 | 65.96% → 65.96% | 79.05% → 79.05% | 7 → 7 of 24 |
| Fourth crossing | 184 | 14.84 → 16.03 | 1,410 → 1,377 | 20.34% → 22.20% | 59.70% → 65.17% | 8 → 9 of 45 |
| Night crossing | 349 | 7.15 → 8.43 | 4,369 → 4,369 | 58.83% → 58.83% | 64.56% → 64.56% | 41 → 41 of 217 |

[First paired run](metrics.json) · [Reverse-order run](timing-repeat.json) · [Fourth crossing annotations and outcomes](uav0000305_00000_v/labeled-people.csv)

## Timing by pass

| Scene | First paired pass | Reverse-order pass |
|---|---:|---:|
| Basketball court | 15.89 → 15.60 | 11.52 → 15.07 |
| Original road | 13.90 → 14.58 | 12.33 → 14.44 |
| Third crossing | 9.52 → 12.12 | 8.59 → 8.98 |
| Fourth crossing | 18.41 → 17.46 | 12.43 → 14.81 |
| Night crossing | 7.66 → 9.54 | 6.70 → 7.55 |

The candidate prepares the preview and dense crowd motion while the detector works. The preview and dense crowd-motion analysis share an anti-aliased half-size image for large downscales. This changes the dense motion and luma inputs on large frames. Detection still uses the original frame. Sparse tracking reuses the previous patch samples for surviving boxes. Frames dominated by distant detections use a narrower and taller rectangle for boxes under 26 source pixels tall. The fourth crossing informed this calibration. This measures regression performance on familiar scenes.

The fourth crossing recovered 35 appearances and lost 2. Its aggregate subgroup counts and overall recall are listed above. All annotation-level hit and miss decisions were identical on the other four scenes, including the 1,676 partial-occlusion and 98 small-and-occluded hits on the original road. Both runs reproduced the same per-annotation outcomes and aggregate accuracy counts. The court and fourth crossing were slightly slower in the first pass and faster in the reverse pass. Combined throughput rose on all five scenes.

## Reproduce

Prepare the five sequences from the [preceding benchmark](../visdrone-throughput/README.md). The reverse patch restores the preceding release pipeline in a temporary directory.

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-refinement').Path
$scratch = Join-Path $env:TEMP ('gs-refinement-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
$profiles = @("--baseline-version","throughput","--baseline-source","$scratch/backend/edge_pipeline.py","--baseline-detector","$scratch/backend/aerial_detector.py","--candidate-backend","edgefirst-yolov8s-openvino-int8-cpu","--include-night-crossing")
python -m benchmarks.compare_visdrone @profiles --output "$scratch/first"
python -m benchmarks.compare_visdrone @profiles --reverse-order --output "$scratch/repeat"
```
