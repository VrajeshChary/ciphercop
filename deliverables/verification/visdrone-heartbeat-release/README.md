# 4K recall and live rendering throughput

Both versions processed 2,647 labeled VisDrone MOT frames. The eight established clips use the preceding frame ranges. The fresh test-dev crossing `uav0000355_00001_v` uses frames 1–160 and was held out of tuning. Only its first-frame preview and aggregate annotation count informed scene selection.

Precision and recall use one-to-one IoU ≥ 0.50 matching with the preceding benchmark’s ignored-region rules. FPS measures CPU processing, including decoding, detection, crowd analysis, privacy masking, and drawing. It excludes network streaming and scoring.

| Scene | Frames | CPU FPS | Precision | Recall | False positives |
|---|---:|---:|---:|---:|---:|
| Basketball court | 400 | 9.99 → 10.78 | 83.80% → 83.80% | 79.50% → 79.50% | 3,058 → 3,058 |
| Original road | 275 | 16.77 → 15.55 | 67.56% → 67.56% | 58.84% → 58.84% | 1,549 → 1,549 |
| Third crossing | 233 | 9.41 → 9.60 | 65.96% → 65.96% | 79.05% → 79.05% | 3,793 → 3,793 |
| Fourth crossing | 184 | 15.16 → 15.58 | 29.18% → 29.18% | 65.17% → 65.17% | 954 → 954 |
| Night crossing | 349 | 8.87 → 9.19 | 58.83% → 58.83% | 64.56% → 64.56% | 4,369 → 4,369 |
| Intersection | 300 | 16.73 → 18.39 | 11.58% → 11.58% | 70.80% → 70.80% | 3,705 → 3,705 |
| 4K crossing | 600 | 8.65 → 8.59 | 50.73% → 52.52% | 37.17% → 38.00% | 436 → 415 |
| Test-dev overpass | 146 | 6.46 → 7.13 | 39.78% → 39.78% | 78.18% → 78.18% | 4,202 → 4,202 |
| Fresh test-dev roundabout | 160 | 17.51 → 19.08 | 46.09% → 46.09% | 31.83% → 31.83% | 248 → 248 |

## 4K windows

| Window | Matched appearances | Recall | Precision | False positives |
|---|---:|---:|---:|---:|
| 1–300 | 249 → 249 of 300 | 83.00% → 83.00% | 65.35% → 65.35% | 132 → 132 |
| 301–600 | 200 → 210 of 908 | 22.03% → 23.13% | 39.68% → 42.60% | 304 → 283 |

The 4K pass runs a tighter crop around recent small detections. A supplemental person box needs an overlapping proposal from the regular views. The UHD output rejects person boxes narrower than 12 source pixels. The update recovered 10 previously missed appearances, all unoccluded, and preserved every previously matched appearance. In frames 301–600, the partial-occlusion count stayed at 4 of 313. All 145 heavily occluded labels occur in frames 301–445 and follow track 26 behind a roadside cabinet. Neither version matched those labels. Small and occluded matches across the full clip stayed at 48 of 84.

Measured CPU throughput in frames 301–600 rose from 8.61 to 8.74 FPS. The full 600 frames measured 8.65 → 8.59 FPS.

The new label-occupancy index preserves candidate order, pixel output, and the four-pixel buffer from the preceding renderer. Against the previous renderer, it produced the same placement and pixels on 54 crowded fixtures. Layout on those fixtures measured 36.38 → 12.82 ms per frame. That measurement covers layout alone.

[Paired metrics](metrics.json) · [4K annotation outcomes](uav0000268_05773_v/labeled-people.csv) · [Fresh crossing annotation outcomes](uav0000355_00001_v/labeled-people.csv)

## Established night timing

The main table uses the suite pass. The repeat swaps the baseline and candidate order. Its larger speed difference shows why the two timings are reported separately.

| Run | FPS before | FPS after |
|---|---:|---:|
| Full suite | 8.87 | 9.19 |
| Reverse order | 10.27 | 17.69 |

[Reverse-order night measurements](night-repeat/metrics.json)

Two warmed pipelines shared the compiled model, kept independent tracking state, and alternated execution order frame by frame. Night throughput was **16.30 → 17.38 FPS** across all 349 frames. Counts, detection methods and annotated pixels matched on every frame. On 4K frames 1–150, throughput was **12.48 → 11.81 FPS**. The 4K timing improvements were limited to the latter half of the full-clip run. [Raw frame-matched timings](timing-interleaved.json)

## Verification output

[Frontend build stdout](frontend-build.stdout.txt) · [Pytest stdout](pytest.stdout.txt) · [Video replay stdout](verify_video_replay.stdout.jsonl)

## Reproduce

Prepare the [eight established clips](../visdrone-uhd-detail/README.md). Add frames 1–160 and the original annotations for `uav0000355_00001_v`. [Pinned MOT test-dev mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-test-dev/VisDrone2019-MOT-test-dev)

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-heartbeat-release').Path
$scratch = Join-Path $env:TEMP ('gs-heartbeat-bench-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
$profiles = @("--baseline-version","uhd-detail","--baseline-source","$scratch/backend/edge_pipeline.py","--baseline-detector","$scratch/backend/aerial_detector.py","--candidate-backend","edgefirst-yolov8s-openvino-int8-cpu","--include-testdev-roundabout","--cache","$env:TEMP/GarudaSense-VisDrone-recovery")
python -m benchmarks.compare_visdrone @profiles --output "$scratch/full"
python -m benchmarks.compare_visdrone @profiles --only-scene uav0000117_02622_v --output "$scratch/night"
```
