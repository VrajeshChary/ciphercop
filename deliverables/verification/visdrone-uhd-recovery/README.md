# 4K person recovery and night throughput

Both versions processed 2,487 labeled VisDrone MOT frames. The six established clips keep their prior frame ranges. The original 4K crossing uses frames 1–600. The test-dev pedestrian overpass `uav0000297_00000_v` uses all 146 frames. Only its first-frame preview and total annotation count were used to select it. Its detections and labels were kept out of threshold tuning.

Precision and recall use one-to-one matching at IoU ≥ 0.50 with the same ignored-region rules as earlier reports. A labeled appearance is one annotation in one frame. Small labels have a source height under 32 pixels. CPU FPS includes decode, inference, crowd analysis, masking and drawing. It excludes scoring and network streaming.

| Scene | Frames | CPU FPS | Precision | Recall | False positives | Small and occluded hits |
|---|---:|---:|---:|---:|---:|---:|
| Basketball court | 400 | 9.37 → 12.31 | 83.80% → 83.80% | 79.50% → 79.50% | 3,058 → 3,058 | 632 → 632 of 1,156 |
| Original road | 275 | 14.06 → 13.53 | 67.56% → 67.56% | 58.84% → 58.84% | 1,549 → 1,549 | 98 → 98 of 396 |
| Third crossing | 233 | 7.77 → 8.27 | 65.96% → 65.96% | 79.05% → 79.05% | 3,793 → 3,793 | 7 → 7 of 24 |
| Fourth crossing | 184 | 16.58 → 13.98 | 29.18% → 29.18% | 65.17% → 65.17% | 954 → 954 | 9 → 9 of 45 |
| Night crossing | 349 | 6.91 → 7.06 | 58.83% → 58.83% | 64.56% → 64.56% | 4,369 → 4,369 | 41 → 41 of 217 |
| Intersection | 300 | 13.68 → 13.04 | 11.58% → 11.58% | 70.80% → 70.80% | 3,705 → 3,705 | 3 → 3 of 35 |
| 4K crossing | 600 | 8.85 → 5.90 | undefined → 35.12% | 0.00% → 29.30% | 0 → 654 | 0 → 37 of 84 |
| Reserved test-dev overpass | 146 | 8.23 → 8.26 | 39.78% → 39.78% | 78.18% → 78.18% | 4,202 → 4,202 | 8 → 8 of 10 |

At UHD sizes (at least 3,200 pixels on the long side and 1,600 on the short side), four overlapping crops replace the single full-frame pass. The detector reconciles boxes across crops and refreshes them through inference at least every third frame. The intermediate frames retain pixel-based motion checks. The closer views keep their directly localized tiny boxes and can accept lower-confidence ones with support from a separate detector pass. The four crops trade processing speed for finer person detail.

The overlay now reuses per-cell statistics for the lifetime of the flow field and draws consecutive trails of the same color in one call. The detection and scoring paths on the other seven scenes returned the same matched annotations and false-positive counts.

The 4K crossing recovered 354 of 1,208 labeled appearances. It still missed 854, including all 145 heavily occluded appearances. Baseline precision is undefined because it produced no scored detections.

| 4K frame window | Matches after | Recall after | Precision after | False positives after |
|---|---:|---:|---:|---:|
| 1–300 | 231 of 300 | 77.00% | 43.26% | 303 |
| 301–600 | 123 of 908 | 13.55% | 25.95% | 351 |

[Paired metrics](metrics.json) · [4K annotation outcomes](uav0000268_05773_v/labeled-people.csv) · [Test-dev annotation outcomes](uav0000297_00000_v/labeled-people.csv)

## Night timing by run order

The night FPS in the main table divides total frames by total processing time across both orders. Other FPS values in that table come from the suite run.

| Run | Before CPU FPS | After CPU FPS |
|---|---:|---:|
| Suite run | 7.16 | 7.54 |
| Order-reversed night repeat | 6.68 | 6.64 |

[Night repeat metrics](night-repeat/metrics.json)

### Frame-matched night check

Two warmed pipelines used the same compiled model and kept independent tracking state. On each source frame, the benchmark alternated which version ran first. All 349 rendered frame pairs were pixel-identical. Full frame processing measured **7.39 → 7.41 FPS** (+0.29%). The measured night improvement was small. [Raw frame-matched timings](night-interleaved.json)

## Reproduce

Prepare the first six scenes from the [prior benchmark](../visdrone-intersection-precision/README.md). Add the first 600 numbered JPEGs and the original annotations for `uav0000268_05773_v` from MOT val. Add the 146 numbered JPEGs and original annotations for `uav0000297_00000_v` from MOT test-dev. The archived frames and labels are available in the pinned mirrors. [MOT validation mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-val/VisDrone2019-MOT-val) · [MOT test-dev mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-test-dev/VisDrone2019-MOT-test-dev)

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-uhd-recovery').Path
$scratch = Join-Path $env:TEMP ('gs-uhd-recovery-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
$profiles = @("--baseline-version","intersection-precision","--baseline-source","$scratch/backend/edge_pipeline.py","--baseline-detector","$scratch/backend/aerial_detector.py","--candidate-backend","edgefirst-yolov8s-openvino-int8-cpu","--include-testdev-crossing","--cache","$env:TEMP/GarudaSense-VisDrone-recovery")
python -m benchmarks.compare_visdrone @profiles --output "$scratch/full"
python -m benchmarks.compare_visdrone @profiles --only-scene uav0000117_02622_v --output "$scratch/night-repeat"
```
