# Distant-person false-positive evaluation

The frozen previous release and the candidate ran on the same 1,741 labeled VisDrone MOT validation frames. The five regression scenes follow the preceding frame ranges. The reserved intersection uses frames 1–300 of `uav0000182_00000_v`. A first-frame preview established that it was an intersection, and its detections and ground-truth outcomes were held out of tuning. Training-set overlap of the upstream detector weights was not audited.

Precision and recall use one-to-one box matching at IoU ≥ 0.50 with the same ignored regions as the prior benchmark. Small labels are under 32 pixels tall in the source. CPU FPS includes decode, detection, crowd analysis, privacy masking and overlays. It excludes scoring and network streaming.

| Scene | Frames | Combined CPU FPS | Precision | Recall | False positives | Small and occluded hits |
|---|---:|---:|---:|---:|---:|---:|
| Basketball court | 400 | 13.75 → 14.12 | 83.80% → 83.80% | 79.50% → 79.50% | 3,058 → 3,058 | 632 → 632 of 1,156 |
| Original road | 275 | 11.48 → 12.25 | 67.56% → 67.56% | 58.84% → 58.84% | 1,549 → 1,549 | 98 → 98 of 396 |
| Third crossing | 233 | 9.90 → 9.40 | 65.96% → 65.96% | 79.05% → 79.05% | 3,793 → 3,793 | 7 → 7 of 24 |
| Fourth crossing | 184 | 11.00 → 10.91 | 22.20% → 29.18% | 65.17% → 65.17% | 1,377 → 954 | 9 → 9 of 45 |
| Night crossing | 349 | 9.53 → 10.23 | 58.83% → 58.83% | 64.56% → 64.56% | 4,369 → 4,369 | 41 → 41 of 217 |
| Unseen intersection | 300 | 12.85 → 15.98 | 9.31% → 9.31% | 70.80% → 70.80% | 4,727 → 4,727 | 3 → 3 of 35 |

The candidate changes the existing distant-person path. A frame needs at least six reported person proposals and at least 60% must be shorter than 24 source pixels. If a majority of proposals shorter than 26 source pixels are wider than tall, the pipeline drops square or narrow boxes under that size before cropping. The model, motion verification and general upright-person path retain their previous processing.

All six scenes reproduced the same annotation-level hit and miss outcomes before and after, in both run orders. On the fourth crossing the candidate kept all 393 matches and removed 423 scored false positives (30.7%). The fourth crossing informed selection of the shape rule. The reserved intersection kept all 485 matches and stayed at 9.31% precision. A labeled appearance is a single annotation in one frame.

[Paired metrics](metrics.json) · [Fourth crossing outcomes](uav0000305_00000_v/labeled-people.csv) · [Reserved intersection outcomes](uav0000182_00000_v/labeled-people.csv)

## Timing by run order

Combined FPS divides total frames by total processing time from both runs. The table shows the per-run FPS variation.

| Scene | First paired run | Reverse-order run |
|---|---:|---:|
| Basketball court | 15.43 → 18.54 | 12.41 → 11.40 |
| Original road | 15.13 → 11.40 | 9.25 → 13.22 |
| Third crossing | 8.51 → 8.43 | 11.83 → 10.61 |
| Fourth crossing | 9.64 → 10.71 | 12.82 → 11.13 |
| Night crossing | 10.06 → 9.29 | 9.05 → 11.38 |
| Unseen intersection | 11.34 → 10.32 | 14.82 → 35.37 |

[Reverse-order metrics](timing-repeat.json)

### Frame-matched timing check

Whole-clip timings varied substantially between sessions. The same candidate scored 10.32 and 35.37 FPS on the reserved intersection with identical detections. To check the third and fourth crossings more closely, a shared, warmed pipeline alternated the frozen and current `detect_pedestrians` methods during playback. The remaining pipeline code was identical. Four playbacks per clip assigned each source frame twice to each method, balanced across detector and tracking frames. Full frame processing was timed for each assignment.

| Scene | Frames per version | Interleaved CPU FPS |
|---|---:|---:|
| Third crossing | 466 | 25.68 → 25.77 (+0.34%) |
| Fourth crossing | 368 | 41.46 → 41.39 (−0.18%) |

The interleaved comparison was within 0.4% on both crossings. Its absolute FPS reflects the conditions during that separate check. [Per-frame interleaved timings](interleaved-timing.json)

## Reproduce

Prepare the [five existing scenes](../visdrone-refinement/README.md). Add the first 300 numbered JPEGs and the corresponding original `annotations.txt` for `uav0000182_00000_v` to the same cache. The archived labels and frames are in the [pinned VisDrone MOT validation mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-val/VisDrone2019-MOT-val).

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-crossing-precision').Path
$scratch = Join-Path $env:TEMP ('gs-crossing-precision-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
$profiles = @("--baseline-version","refinement","--baseline-source","$scratch/backend/edge_pipeline.py","--baseline-detector","$scratch/backend/aerial_detector.py","--candidate-backend","edgefirst-yolov8s-openvino-int8-cpu","--include-unseen-crossing")
python -m benchmarks.compare_visdrone @profiles --output "$scratch/first"
python -m benchmarks.compare_visdrone @profiles --reverse-order --output "$scratch/repeat"
```
