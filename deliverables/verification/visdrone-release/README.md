# GarudaSense release evaluation

The frozen baseline comes from commit `c445883`. Both versions processed the same JPEGs and annotations in separate processes after warming up. Processing FPS includes decode, inference, motion, crowd analysis, privacy masking and rendered overlays. It excludes network streaming and scoring. Precision and recall use one-to-one IoU ≥ 0.50 matching with VisDrone ignore regions. Small means under 32 source pixels tall.

| Scene | Profile | Frames | False positives | Precision | Recall | Partial occlusion | Small and occluded | CPU FPS |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Basketball court (uav0000086_00000_v) | Before | 400 | 3,075 | 83.73% | 79.53% | 4,714/6,700 (70.36%) | 632/1,156 (54.67%) | 12.79 |
| Basketball court (uav0000086_00000_v) | After | 400 | 3,058 | 83.80% | 79.50% | 4,714/6,700 (70.36%) | 632/1,156 (54.67%) | 12.30 |
| Original crossing (uav0000339_00001_v) | Before | 275 | 1,558 | 67.43% | 58.84% | 1,676/3,397 (49.34%) | 98/396 (24.75%) | 14.81 |
| Original crossing (uav0000339_00001_v) | After | 275 | 1,549 | 67.56% | 58.84% | 1,676/3,397 (49.34%) | 98/396 (24.75%) | 11.56 |
| Third crossing (uav0000137_00458_v) | Before | 233 | 3,824 | 65.80% | 79.13% | 5,787/7,416 (78.03%) | 7/24 (29.17%) | 17.84 |
| Third crossing (uav0000137_00458_v) | After | 233 | 3,793 | 65.96% | 79.05% | 5,780/7,416 (77.94%) | 7/24 (29.17%) | 19.46 |
| Fourth crossing (uav0000305_00000_v) | Before | 184 | 1,615 | 16.32% | 52.24% | 5/45 (11.11%) | 5/45 (11.11%) | 28.06 |
| Fourth crossing (uav0000305_00000_v) | After | 184 | 1,615 | 16.32% | 52.24% | 5/45 (11.11%) | 5/45 (11.11%) | 29.70 |
| Reserved night crossing (uav0000117_02622_v) | Before | 349 | 4,412 | 58.63% | 64.65% | 2,798/4,939 (56.65%) | 41/217 (18.89%) | 16.67 |
| Reserved night crossing (uav0000117_02622_v) | After | 349 | 4,369 | 58.83% | 64.56% | 2,794/4,939 (56.57%) | 41/217 (18.89%) | 18.02 |

The court and original crossing cover the same frame ranges as previous runs. The first three scenes informed this update. The fourth crossing remained outside this tuning pass, but its prior aggregate scores were known. The fifth sequence (`uav0000117_02622_v`) was reserved for this evaluation. Its first frame was previewed to identify the scene. Upstream training-scene overlap was not audited. The benchmark measures scene performance on the same CPU in one paired pass.

The original crossing reproduced all 5,483 annotation-level hit and miss decisions. The third crossing had 31 fewer false positives and seven fewer matched appearances. Its small-and-occluded subgroup kept all seven hits. On the reserved night crossing, false positives fell by 43 and overall hits fell by nine. The fourth crossing still had low precision at 16.32%. Throughput increased on the third, fourth and night crossings and decreased on the court and original crossing in this run. See [machine-readable results](metrics.json).

## Reproduce

Use the original JPEGs and annotations in the benchmark cache. Source frames and labels for all five scenes are in the [pinned VisDrone MOT validation mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-val/VisDrone2019-MOT-val).

```powershell
$baseline = Join-Path $env:TEMP ('gs-release-baseline-' + [guid]::NewGuid())
New-Item -ItemType Directory $baseline | Out-Null
git show c445883:backend/edge_pipeline.py | Set-Content "$baseline/edge_pipeline.py" -Encoding utf8
git show c445883:backend/aerial_detector.py | Set-Content "$baseline/aerial_detector.py" -Encoding utf8
python -m benchmarks.compare_visdrone --baseline-version antigravity --baseline-source "$baseline/edge_pipeline.py" --baseline-detector "$baseline/aerial_detector.py" --candidate-backend edgefirst-yolov8s-openvino-int8-cpu --include-night-crossing --output "$baseline/results"
```
