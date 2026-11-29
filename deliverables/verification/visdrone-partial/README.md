# GarudaSense partial-occlusion regression

Both profiles processed all 675 frames on the same Intel Core i5-13450HX CPU. The baseline is the previously deployed VisDrone YOLO11n INT8 configuration. The updated profile uses the shipped EdgeFirst YOLOv8s OpenVINO model. Each scene has separate CSVs containing every labeled person appearance and every scored frame.

| Scene | Profile | False positives | Precision | Overall recall | Small hits | Partial hits | Heavy hits | Processing FPS |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Court | Before | 3,915 | 77.74% | 68.70% | 865/1,870 (46.26%) | 3,521/6,700 (52.55%) | 500/1,531 (32.66%) | 10.92 |
| Court | After | 3,265 | 82.56% | 77.65% | 1,055/1,870 (56.42%) | 4,496/6,700 (67.10%) | 637/1,531 (41.61%) | 16.17 |
| Road | Before | 1,632 | 63.46% | 51.69% | 83/561 (14.80%) | 1,407/3,397 (41.42%) | 68/272 (25.00%) | 11.53 |
| Road | After | 1,573 | 66.58% | 57.16% | 99/561 (17.65%) | 1,663/3,397 (48.95%) | 71/272 (26.10%) | 13.17 |

A hit means one labeled person matched at IoU ≥ 0.50 in one frame. Both VisDrone human categories count. Small means under 32 source pixels tall. Matching, ignore regions and frame ranges follow the previous benchmark. All 25,388 baseline per-appearance hit flags reproduced the preceding report. The basketball clip covers frames 65–464 and the road clip covers frames 1–275. Timing includes decoding, inference or patch verification, crowd measurements, privacy masking and drawing. Browser delivery and metric scoring are outside the timer. Each run warms up first. The baseline runs first on the court and second on the road. FPS varies with machine load.

The full detector runs at least every third frame. On intervening frames, optical flow estimates displacement and a normalized correlation check verifies the image patch. A failed patch check removes that box immediately. A newly entering person can take up to two frames to appear. Hard cuts and source changes reset temporal state. The dashboard identifies the method used for each frame.

Both scenes informed model, resolution and threshold selection, including checks on cached full-scene proposals. These are regression measurements. Performance on an unseen crossing remains unmeasured.

## Frame processing

- The court used 134 detector passes and 266 patch-verified frames. Small-and-occluded hits rose from 419 to 553 of 1,156. [Court per-frame results](uav0000086_00000_v/per-frame.csv) · [Court annotation matches](uav0000086_00000_v/labeled-people.csv)
- The road used 92 detector passes and 183 patch-verified frames. Both configurations matched 83 of 396 small-and-occluded appearances. [Road per-frame results](uav0000339_00001_v/per-frame.csv) · [Road annotation matches](uav0000339_00001_v/labeled-people.csv)

## Reproduce

Use the original JPEGs and annotation files from the [previous comparison](../visdrone-two-scenes/README.md). From the repository root, restore the prior pipeline in a temporary folder and score both configurations. The benchmark checks the archived source hashes and the active inference backend.

```powershell
$reportDir = (Resolve-Path 'deliverables/verification/visdrone-partial').Path
$scratch = Join-Path $env:TEMP ('GarudaSense-partial-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_support.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$reportDir/restore-baseline.patch"
python -m benchmarks.compare_visdrone --baseline-version visdrone-precision --baseline-source "$scratch/backend/edge_pipeline.py" --baseline-support "$scratch/backend/aerial_support.py" --candidate-backend edgefirst-yolov8s-openvino-int8-cpu --output "$scratch/results"
```
