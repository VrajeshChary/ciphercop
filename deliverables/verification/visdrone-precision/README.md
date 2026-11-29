# GarudaSense precision and occlusion comparison

This rerun compares the previously deployed 1,536-pixel OpenVINO INT8 pipeline against the candidate on the same two labeled VisDrone recordings. Their errors were already inspected during earlier development. The results measure behavior on these regression scenes; validation on a previously unseen sequence is a separate question.

The court comparison covers frames 65–464 with 19,905 person appearances, including 1,870 under 32 source pixels tall. The road comparison covers frames 1–275 with 5,483 person appearances, including 561 under 32 pixels tall. Road heavy occlusion spans 272 appearances across five anonymous tracks. Restoring the earlier 960-pixel result requires 51 hits in that subgroup. The previously deployed INT8 version scored 39.

Each configuration runs in a separate process, warms up on three frames, reopens the source and processes each scored frame exactly once. On the court the baseline runs first; on the road the candidate runs first. Processing time covers original JPEG decode, inference, frame measurements, privacy blur and drawing. Scoring, browser rendering and network transport are outside the timer. Matching uses the same one-to-one IoU ≥ 0.50 rule, ignored regions and human classes as the preceding evaluation. FPS is one CPU run per configuration and scene.

The scene directories contain paired per-person hit flags, per-frame precision counts and timings, and small, partially occluded and heavily occluded subgroup totals. Baseline parity can be checked against the earlier `visdrone-two-scenes/metrics.json`. The original data, annotation definitions and replay extraction steps are documented in the [preceding comparison](../visdrone-two-scenes/README.md).

The main resolution and confidence sweep used frames 65, 77, …, 461 on the court (34 frames) and 1, 13, …, 265 on the road (23 frames). `nonselection-metrics.json` excludes those frames from the paired results. It uses 366 court frames and 252 road frames. An earlier temporal prototype inspected the first 128 scored frames per scene and road frames 40, 100, 150, 180, 200 and 218. The final cutoff adjustment was checked on cached predictions from both full scenes. The secondary results therefore describe the frames outside the main threshold sweep, with the same scene-specific development exposure.

## Measured results

The new pipeline runs a VisDrone-specific YOLO11n INT8 model every frame on CPU. It alternates 1,280 and 960 input resolution. It uses overlap and confidence from consecutive fresh detections to support weak candidates and accepts sufficiently confident current detections independently. The measurements use an Intel Core i5-13450HX. Every scored frame reported its expected backend. The independent frozen INT8 baseline reproduced the previous run's hit flags for all 25,388 labeled appearances.

| Scene | Pipeline | False positives | Precision | Recall | F1 | Small hits | Partial hits | Heavy hits | FPS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Court | Previous | 6,268 | 68.12% | 67.30% | 67.71% | 745 / 1,870 | 3,490 / 6,700 | 500 / 1,531 | 9.58 |
| Court | Updated | 3,915 | 77.74% | 68.70% | 72.94% | 865 / 1,870 | 3,521 / 6,700 | 500 / 1,531 | 12.52 |
| Road | Previous | 1,789 | 61.97% | 53.16% | 57.23% | 56 / 561 | 1,599 / 3,397 | 39 / 272 | 9.02 |
| Road | Updated | 1,632 | 63.46% | 51.69% | 56.97% | 83 / 561 | 1,407 / 3,397 | 68 / 272 | 11.05 |

The road heavy-occlusion improvement exceeds the earlier 51-hit reference. Dataset track 39 accounted for 66 of the new hits, up from 39 in the prior run, across 220 heavy appearances. Track 17 contributed two of three. Tracks 8, 12 and 42 still had no heavy-occlusion hits. On the road, the reduction in partial-occlusion hits lowered overall recall.

| Frames outside the main threshold sweep | False positives, previous → updated | Small hits, previous → updated | Heavy hits, previous → updated | FPS, previous → updated |
| --- | ---: | ---: | ---: | ---: |
| Court, 366 frames | 5,746 → 3,567 | 682 → 783 of 1,712 | 457 → 460 of 1,399 | 9.57 → 12.65 |
| Road, 252 frames | 1,665 → 1,475 | 53 → 74 of 514 | 36 → 63 of 249 | 9.04 → 11.15 |

## Reproduce

Use the cache preparation steps from the preceding comparison. The active repository includes the original YOLOv8n OpenVINO bundle and the VisDrone-specific YOLO11n model. Run these PowerShell commands from the repository root to restore the old 1536-pixel implementation in a separate directory and benchmark it against the current source.

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-precision').Path
$scratch = Join-Path $env:TEMP ("GarudaSense-precision-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path "$scratch/backend" -Force | Out-Null
Copy-Item 'backend/edge_pipeline.py' "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
python -m benchmarks.compare_visdrone --baseline-version int8-1536 --baseline-source "$scratch/backend/edge_pipeline.py" --candidate-backend visdrone-yolo11n-openvino-int8-cpu --selection-frames "$report/selection-frames.json" --output "$scratch/results"
```
