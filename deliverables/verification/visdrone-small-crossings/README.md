# GarudaSense small, occluded person benchmark

Both configurations processed every frame through the local video pipeline on the same Intel Core i5-13450HX CPU. The baseline is the frozen detector from the [previous paired run](../visdrone-partial/README.md). The model weights, inference cadence, human classes, ignored regions and IoU ≥ 0.50 matching rule were shared. Small means under 32 source pixels tall. Occluded includes VisDrone occlusion codes 1 and 2. Each hit counts one appearance in one frame.

| Scene | Profile | Small and occluded | Partially occluded | False positives | Heavily occluded | Precision | Overall recall | CPU FPS |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Basketball court | Before | 553/1,156 (47.84%) | 4,496/6,700 (67.10%) | 3265 | 637/1,531 (41.61%) | 82.56% | 77.65% | 20.11 |
| Basketball court | After | 632/1,156 (54.67%) | 4,714/6,700 (70.36%) | 3075 | 680/1,531 (44.42%) | 83.73% | 79.53% | 19.44 |
| Original crossing | Before | 83/396 (20.96%) | 1,663/3,397 (48.95%) | 1573 | 71/272 (26.10%) | 66.58% | 57.16% | 15.73 |
| Original crossing | After | 98/396 (24.75%) | 1,676/3,397 (49.34%) | 1558 | 71/272 (26.10%) | 67.43% | 58.84% | 16.74 |
| Reserved crossing | Before | 6/24 (25.00%) | 5,788/7,416 (78.05%) | 3803 | 2/37 (5.41%) | 65.95% | 79.22% | 12.07 |
| Reserved crossing | After | 7/24 (29.17%) | 5,777/7,416 (77.90%) | 3822 | 2/37 (5.41%) | 65.81% | 79.11% | 11.11 |

| Scene | Small, occluded appearances | Newly matched | Previously matched, now missed | Missed after update |
|---|---:|---:|---:|---:|
| Basketball court | 1,156 | 111 | 32 | 524 |
| Original crossing | 396 | 15 | 0 | 298 |
| Reserved crossing | 24 | 1 | 0 | 17 |

FPS covers decode, detection or motion verification, crowd measurements, privacy masking and drawing. It excludes scoring, browser rendering and network delivery. Each configuration processed each clip twice in opposite execution orders. The headline rate divides all processed frames by their combined processing time. All accuracy counts agreed across repeats.

| Scene | Previous FPS by run | Updated FPS by run |
|---|---:|---:|
| Basketball court | 20.53, 19.71 | 19.15, 19.73 |
| Original crossing | 15.78, 15.67 | 16.55, 16.93 |
| Reserved crossing | 12.26, 11.89 | 10.03, 12.45 |

## Evaluation scope

The original road and court clips were used for calibration. The third sequence, uav0000137_00458_v, was reserved before tuning. Its first frame was inspected to confirm that it depicts a crossing. All 233 frames were scored after the candidate was frozen. This holdout applies to local development. The upstream training corpus has not been audited for scene overlap. The original sequence ranges were road frames 1–275 and court frames 65–464.

The update calibrates the confidence thresholds and reported bounding-box dimensions of proposals under 40 pixels high. Optical flow still uses the original image regions. A localization improvement can change an IoU match even when a person was already proposed. New arrivals can still wait up to two frames for a detector pass.

## Reproduce

Use the preceding benchmark’s original clips and the reserved sequence from the [pinned VisDrone2019-MOT-val mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-val/VisDrone2019-MOT-val). Place its numbered JPEGs and corresponding annotations.txt under %TEMP%/GarudaSense-VisDrone-val/uav0000137_00458_v. Run from the project root.

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-small-crossings').Path
$scratch = Join-Path $env:TEMP ('GarudaSense-small-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
$opts = @("--baseline-version","visdrone-partial","--baseline-source","backend/edge_pipeline.py","--baseline-detector","$scratch/backend/aerial_detector.py","--candidate-backend","edgefirst-yolov8s-openvino-int8-cpu","--include-held-out-crossing")
python -m benchmarks.compare_visdrone @opts --output "$scratch/run1"
python -m benchmarks.compare_visdrone @opts --reverse-order --output "$scratch/run2"
```
