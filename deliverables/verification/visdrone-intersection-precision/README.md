# Intersection false-positive evaluation

The frozen baseline and candidate processed the same 2,041 labeled VisDrone MOT frames. The six earlier clips keep their previous ranges. `uav0000268_05773_v` frames 1–300 were reserved for evaluation, with exposure limited to a first-frame preview and an aggregate annotation count during clip selection.

Precision and recall use one-to-one box matching at IoU ≥ 0.50 with the previous ignored-region rules. A labeled appearance is one annotation in one frame. Small labels are under 32 source pixels tall. FPS includes decoding, detection, crowd analysis, privacy masking and overlays. It excludes metric scoring and network streaming.

| Scene | Frames | CPU FPS | Precision | Recall | False positives | Small and occluded hits |
|---|---:|---:|---:|---:|---:|---:|
| Basketball court | 400 | 16.15 → 16.30 | 83.80% → 83.80% | 79.50% → 79.50% | 3,058 → 3,058 | 632 → 632 of 1,156 |
| Original road | 275 | 15.31 → 16.27 | 67.56% → 67.56% | 58.84% → 58.84% | 1,549 → 1,549 | 98 → 98 of 396 |
| Third crossing | 233 | 8.70 → 10.20 | 65.96% → 65.96% | 79.05% → 79.05% | 3,793 → 3,793 | 7 → 7 of 24 |
| Fourth crossing | 184 | 16.01 → 15.30 | 29.18% → 29.18% | 65.17% → 65.17% | 954 → 954 | 9 → 9 of 45 |
| Night crossing | 349 | 10.06 → 7.73 | 58.83% → 58.83% | 64.56% → 64.56% | 4,369 → 4,369 | 41 → 41 of 217 |
| Intersection | 300 | 13.61 → 16.22 | 9.31% → 11.58% | 70.80% → 70.80% | 4,727 → 3,705 | 3 → 3 of 35 |
| Reserved crossing | 300 | 13.80 → 15.53 | — | 0.00% → 0.00% | 0 → 0 | 0 → 0 of 51 |

The small-person street filter applies to vehicle-heavy frames dominated by short, upright person proposals. It drops near-square boxes in that context and uses two-wheeler evidence to reject some slightly narrower boxes. A bicycle, tricycle, awning-tricycle, or motor proposal must score at least as high as the person classes at that model location and cover at least 70% of the detector box. Motion verification carries that evidence with the corresponding box until the next detector pass. These classes come from the detector’s existing inference output. [EdgeFirst VisDrone model class order](https://huggingface.co/EdgeFirst/visdrone-yolov8-det)

All six original clips reproduced the same annotation-level hit and miss results. The intersection informed threshold selection. It retained all 485 matched appearances and removed 1,022 scored false positives.

## Reserved crossing extension

The first 300 frames of `uav0000268_05773_v` produced zero scored person predictions in either version. We then extended the test to frames 301–600 without changing the implementation. Neither version produced a scored person prediction there either. Across the two windows, both missed all 1,208 labeled person appearances. Precision is undefined because the scored prediction count is zero. The holdout exposes a recall failure shared by both versions.

| Window | CPU FPS | Matched appearances | False positives | Recall |
|---|---:|---:|---:|---:|
| Frames 1–300, both run orders | 13.80 → 15.53 | 0 → 0 of 300 | 0 → 0 | 0.00% → 0.00% |
| Frames 301–600, one paired run | 11.09 → 11.63 | 0 → 0 of 908 | 0 → 0 | 0.00% → 0.00% |

[Extension metrics and counts](reserved-extension/metrics.json)

[Paired metrics](metrics.json) · [Intersection outcomes](uav0000182_00000_v/labeled-people.csv) · [Reserved crossing outcomes](uav0000268_05773_v/labeled-people.csv)

## Timing by run order

The main table combines both run orders by dividing total frames by total processing time.

| Scene | First paired run | Reverse-order run |
|---|---:|---:|
| Basketball court | 17.66 → 18.83 | 14.88 → 14.36 |
| Original road | 15.34 → 16.03 | 15.28 → 16.51 |
| Third crossing | 9.03 → 9.75 | 8.39 → 10.69 |
| Fourth crossing | 14.94 → 16.32 | 17.25 → 14.41 |
| Night crossing | 9.43 → 9.16 | 10.79 → 6.68 |
| Intersection | 14.93 → 18.91 | 12.50 → 14.20 |
| Reserved crossing | 17.95 → 15.62 | 11.21 → 15.43 |

[Reverse-order metrics](timing-repeat.json)

### Same-process timing check

The fourth and night crossings had lower FPS in the combined whole-clip runs. A follow-up replay alternated which of two independently warmed pipeline instances processed each source frame first. Both versions processed all frames in order with their own tracking state. The fourth crossing ran twice with flipped ordering. The night crossing ran once. Per-frame person counts and detector methods were identical in this check.

| Scene | Frames per version | Frame-matched CPU FPS | Change |
|---|---:|---:|---:|
| Fourth crossing | 368 | 11.63 → 11.93 | +2.53% |
| Night crossing | 349 | 9.71 → 9.49 | -2.27% |

The night crossing measured slightly slower in the follow-up. Its much larger whole-clip drop did not repeat at the same magnitude. [Raw timing samples](timing-interleaved.json)

## Reproduce

Prepare the [six existing scenes](../visdrone-crossing-precision/README.md). Add the first 300 numbered JPEGs and corresponding original `annotations.txt` for the reserved crossing to the same cache. For the extension, put the first 600 numbered JPEGs and corresponding labels in a separate cache with the same directory layout. The source frames and labels are in the [pinned VisDrone MOT validation mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-val/VisDrone2019-MOT-val).

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-intersection-precision').Path
$scratch = Join-Path $env:TEMP ('gs-intersection-precision-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
$profiles = @("--baseline-version","crossing-precision","--baseline-source","$scratch/backend/edge_pipeline.py","--baseline-detector","$scratch/backend/aerial_detector.py","--candidate-backend","edgefirst-yolov8s-openvino-int8-cpu","--include-reserved-crossing")
python -m benchmarks.compare_visdrone @profiles --output "$scratch/first"
python -m benchmarks.compare_visdrone @profiles --reverse-order --output "$scratch/repeat"
python -m benchmarks.compare_visdrone @profiles --reserved-crossing-extension --cache "$env:TEMP/GarudaSense-VisDrone-extended" --output "$scratch/extension"
```
