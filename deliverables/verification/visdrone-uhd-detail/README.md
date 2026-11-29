# 4K detail and night throughput

Both versions processed the same 2,666 labeled VisDrone MOT frames. These runs precede the later live-label rendering changes. The eight regression clips use their prior ranges. The reserved test-dev night crossing `uav0000119_02301_v` uses all 179 frames. Its first-frame preview and aggregate annotation count informed selection. It was held out of detector tuning.

Precision and recall use one-to-one matching at IoU ≥ 0.50 with the previous ignored-region rules. A labeled appearance is one annotation in one frame. A small annotation has a source height under 32 pixels. CPU FPS includes decode, inference, crowd analysis, masking and drawing. It excludes metric scoring and network streaming.

| Scene | Frames | CPU FPS | Precision | Recall | False positives | Small and occluded hits |
|---|---:|---:|---:|---:|---:|---:|
| Basketball court | 400 | 10.93 → 12.01 | 83.80% → 83.80% | 79.50% → 79.50% | 3,058 → 3,058 | 632 → 632 of 1,156 |
| Original road | 275 | 11.68 → 11.31 | 67.56% → 67.56% | 58.84% → 58.84% | 1,549 → 1,549 | 98 → 98 of 396 |
| Third crossing | 233 | 8.53 → 8.11 | 65.96% → 65.96% | 79.05% → 79.05% | 3,793 → 3,793 | 7 → 7 of 24 |
| Fourth crossing | 184 | 14.16 → 14.02 | 29.18% → 29.18% | 65.17% → 65.17% | 954 → 954 | 9 → 9 of 45 |
| Night crossing | 349 | 7.99 → 7.19 | 58.83% → 58.83% | 64.56% → 64.56% | 4,369 → 4,369 | 41 → 41 of 217 |
| Intersection | 300 | 16.31 → 13.90 | 11.58% → 11.58% | 70.80% → 70.80% | 3,705 → 3,705 | 3 → 3 of 35 |
| 4K crossing | 600 | 5.00 → 7.41 | 35.12% → 50.73% | 29.30% → 37.17% | 654 → 436 | 37 → 48 of 84 |
| Test-dev overpass | 146 | 9.34 → 7.99 | 39.78% → 39.78% | 78.18% → 78.18% | 4,202 → 4,202 | 8 → 8 of 10 |
| Fresh test-dev night crossing | 179 | 11.09 → 14.14 | 45.48% → 45.48% | 39.46% → 39.46% | 669 → 669 | 55 → 55 of 718 |

## 4K recovery by window

| Frame window | Matches | Recall | Precision | False positives |
|---|---:|---:|---:|---:|
| 1–300 | 231 → 249 of 300 | 77.00% → 83.00% | 43.26% → 65.35% | 303 → 132 |
| 301–600 | 123 → 200 of 908 | 13.55% → 22.03% | 25.95% → 39.68% | 351 → 304 |

The 4K update recovered 137 previously missed appearances and lost 42 previously matched appearances. All 145 heavy-occlusion labels belong to one track behind a roadside cabinet. EdgeFirst, VisDrone YOLO11n and COCO YOLOv8n produced no usable box at IoU ≥ 0.50 in sampled heavily occluded frames. The benchmark still reports 0 → 0 matches there.

The 4K path alternates the upper and lower overlapping bands and adds a closer center view. On steady-state refreshes it runs three crops in place of four. Source changes and hard cuts rebuild the full scan. A box outside the freshly scanned crops carries forward only after the current-frame patch check. A scanned region requires a new proposal. The normal non-4K detector path retained the same per-annotation results.

The preview now uses area sampling for its half-size intermediate image. This changes preview pixels and the input to dense crowd motion. Display-space trail points are cached and rebuilt if the preview scale changes. Detector input on the night clips stays the same.

[Paired metrics](metrics.json) · [4K annotation outcomes](uav0000268_05773_v/labeled-people.csv) · [Fresh night outcomes](uav0000119_02301_v/labeled-people.csv)

## Night timing by run order

The main table combines the two established-night runs by dividing total frames by total processing time. The remaining scenes use the suite run.

| Run | CPU FPS before | CPU FPS after |
|---|---:|---:|
| Suite run | 8.38 | 7.77 |
| Order-reversed night repeat | 7.64 | 6.70 |

[Reverse-order night metrics](night-repeat/metrics.json)

### Frame-matched night timing
Two warmed pipelines with independent tracking state alternated processing order on each of the 349 source frames. CPU FPS measured **8.34 → 8.39**. The combined whole-clip night repeat measured slower while the frame-matched comparison was nearly flat. [Raw frame-matched timings](timing-interleaved.json)

## Reproduce

Prepare the [eight regression scenes](../visdrone-uhd-recovery/README.md). Add all 179 numbered JPEGs and the original annotations for `uav0000119_02301_v` from the same source. [Pinned MOT test-dev mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-test-dev/VisDrone2019-MOT-test-dev)

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-uhd-detail').Path
$scratch = Join-Path $env:TEMP ('gs-uhd-detail-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend", "$scratch/candidate/backend" -Force | Out-Null
git show f95cfcf:backend/edge_pipeline.py | Set-Content -Encoding utf8 "$scratch/candidate/backend/edge_pipeline.py"
git -C "$scratch/candidate" apply --no-index --ignore-space-change "$report/renderer-checkpoint.patch"
Copy-Item "$scratch/candidate/backend/edge_pipeline.py" "$scratch/backend/edge_pipeline.py"
git show f95cfcf:backend/aerial_detector.py | Set-Content -Encoding utf8 "$scratch/backend/aerial_detector.py"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
$profiles = @("--baseline-version","uhd-recovery","--baseline-source","$scratch/backend/edge_pipeline.py","--baseline-detector","$scratch/backend/aerial_detector.py","--candidate-source","$scratch/candidate/backend/edge_pipeline.py","--candidate-backend","edgefirst-yolov8s-openvino-int8-cpu","--include-testdev-night","--cache","$env:TEMP/GarudaSense-VisDrone-recovery")
python -m benchmarks.compare_visdrone @profiles --output "$scratch/full"
python -m benchmarks.compare_visdrone @profiles --only-scene uav0000117_02622_v --output "$scratch/night-repeat"
```
