# Two-scene VisDrone comparison

The baseline is the previous GarudaSense high-resolution default, YOLOv8n at a 960-pixel long edge and 0.25 confidence. The comparison calls each version's actual `process_next_frame` path and scores the boxes it counts. Baseline and candidate run sequentially in separate, warmed processes. The court runs baseline first. The road runs candidate first. FPS includes JPEG decoding, inference, optical flow, privacy blur, overlays and any per-frame postprocessing. Startup, annotation scoring, network and dashboard rendering are outside the timer.

The candidate runs YOLOv8n on every frame using an OpenVINO INT8 CPU export with a 1,536-pixel input. It accepts predicted person boxes under 40 source pixels tall at confidence 0.12 and all other boxes at 0.25. The under-32-pixel evaluation group is defined separately using the reference box. Activation ranges were calibrated using 32 early court frames and 26 unlabeled frames from the bundled sample videos. Configuration selection used 16 early court frames at stride four plus 16 evenly spaced frames of VisDrone training sequence `uav0000013_00000_v` (29 small and eight heavily occluded labels). The two scored windows were excluded from calibration and configuration selection. The court shares its scene with the development frames. The road is a separate scene.

| Validation scene | Scored frames | Scored human appearances | Small | Partially occluded | Heavily occluded |
| --- | --- | ---: | ---: | ---: | ---: |
| Basketball court, uav0000086_00000_v | 65–464 | 19,905 | 1,870 | 6,700 | 1,531 |
| Road crossing, uav0000339_00001_v | 1–275 | 5,483 | 561 | 3,397 | 272 |

Both clips come from VisDrone2019-MOT-val. The second scene was selected using annotation counts before scoring so that each requested subgroup had examples. Small means a ground-truth box less than 32 source pixels tall. Partial and heavy correspond to dataset occlusion codes 1 and 2. The size and occlusion groups overlap. An appearance is one person annotation in one frame, so the same person can recur across frames. [Dataset and annotation format](https://github.com/VisDrone/VisDrone2018-MOT-toolkit) · [Pinned data mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-val/VisDrone2019-MOT-val)

Scored ground truth combines the pedestrian and people classes. Predictions are assigned in descending confidence order. Each human annotation can match one box with intersection-over-union ≥ 0.50. An unmatched prediction is excluded if at least half its area falls in a dataset ignore region. Precision, recall and F1 are calculated at the deployed thresholds. `metrics.json` reports frame ranges, elapsed seconds, FPS, operating-point counts and subgroup scores. Each scene has a CSV of every human annotation with before/after hit flags and a smaller subgroup summary. In `examples.png`, yellow boxes show human annotations.

## Observed results

| Scene and pipeline | Small recall | Partial recall | Heavy recall | Overall precision | Overall recall | F1 | FPS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Court, 960 baseline | 4.60% | 23.49% | 11.04% | 81.62% | 46.67% | 59.38% | 5.55 |
| Court, 1536 INT8 | 39.84% | 52.09% | 32.66% | 68.12% | 67.30% | 67.71% | 9.56 |
| Road, 960 baseline | 0.53% | 26.46% | 18.75% | 74.84% | 34.45% | 47.18% | 5.63 |
| Road, 1536 INT8 | 9.98% | 47.07% | 14.34% | 61.97% | 53.16% | 57.23% | 8.83 |

On the court, the candidate recovered 4,536 baseline misses and lost 429 previous hits. False positives rose from 2,092 to 6,268 over 400 frames. On the road, it recovered 1,136 misses and lost 110 previous hits. False positives rose from 635 to 1,789 over 275 frames. Heavy occlusion on the road covered five anonymous tracks. Both pipelines missed every heavily occluded appearance of four of them. The fifth, ID 39, accounted for all the heavy-occlusion hits in both versions, declining from 51 to 39. Repeated appearances of one person therefore materially affect this result.

The freshly timed court baseline reproduced the previous evaluation's 9,289 true positives, 2,092 false positives and 10,616 misses exactly. Throughput was measured on an Intel Core i5-13450HX, once per configuration and scene. The earlier court baseline ran at 4.97 FPS; the current paired baseline ran at 5.55 FPS.

## Reproduce locally

The replays in `backend/media` contain the original JPEG packets. Their playback rate of 12 FPS is a packaging choice. To reconstruct the input cache, run these PowerShell commands from the repository root with FFmpeg installed.

```powershell
$cache = Join-Path $env:TEMP 'GarudaSense-VisDrone-val'
$report = (Resolve-Path 'deliverables/verification/visdrone-two-scenes').Path
foreach ($scene in 'uav0000086_00000_v','uav0000339_00001_v') {
    $sceneDir = Join-Path $cache $scene
    New-Item -ItemType Directory -Force $sceneDir | Out-Null
    ffmpeg -v error -n -i "backend/media/VisDrone-val-$scene.avi" -c:v copy -start_number 1 "$sceneDir/%07d.jpg"
}
Copy-Item 'deliverables/verification/visdrone-labeled/annotations.txt' "$cache/uav0000086_00000_v"
Copy-Item "$report/uav0000339_00001_v/annotations.txt" "$cache/uav0000339_00001_v"
```

To reproduce this historical run after the precision update, first restore its 1536-pixel INT8 candidate, then its 960-pixel baseline, in temporary directories. The evaluator checks the baseline SHA-256 and both annotation checksums.

```powershell
$scratch = Join-Path $env:TEMP ("GarudaSense-baseline-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path "$scratch/backend" -Force | Out-Null
Copy-Item 'backend/edge_pipeline.py' "$scratch/backend"
$precisionReport = (Resolve-Path 'deliverables/verification/visdrone-precision').Path
git -C $scratch apply --no-index --ignore-space-change "$precisionReport/restore-baseline.patch"
Copy-Item "$scratch/backend/edge_pipeline.py" "$scratch/old-int8.py"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
python -m benchmarks.compare_visdrone --baseline-source "$scratch/backend/edge_pipeline.py" --candidate-source "$scratch/old-int8.py" --cache $cache --output "$scratch/results"
```
