# 4K throughput and occlusion verification

Both versions ran on the nine previous clips and a held-out night intersection (`uav0000120_04775_v`, frames 1–120). Only the first-frame preview was used to choose this holdout. The paired run scored 2,767 labeled frames per version on an Intel Core i5-13450HX. Every annotated appearance matched or missed identically across the two versions. The baseline reproduces the previous release’s accuracy on every established clip.

Precision and recall use one-to-one IoU ≥ 0.50 matching and the existing VisDrone ignored-region rules. CPU FPS includes decode, detection, motion analysis, masking, and rendering. It excludes scoring and network streaming.

| Clip | Frames | Precision | Recall | False positives | CPU FPS |
|---|---:|---:|---:|---:|---:|
| Basketball court | 400 | 83.80% → 83.80% | 79.50% → 79.50% | 3,058 → 3,058 | 9.81 → 12.48 |
| Original road | 275 | 67.56% → 67.56% | 58.84% → 58.84% | 1,549 → 1,549 | 33.05 → 28.16 |
| Third crossing | 233 | 65.96% → 65.96% | 79.05% → 79.05% | 3,793 → 3,793 | 23.29 → 22.73 |
| Fourth crossing | 184 | 29.18% → 29.18% | 65.17% → 65.17% | 954 → 954 | 36.77 → 33.33 |
| Night crossing | 349 | 58.83% → 58.83% | 64.56% → 64.56% | 4,369 → 4,369 | 21.51 → 21.83 |
| Intersection | 300 | 11.58% → 11.58% | 70.80% → 70.80% | 3,705 → 3,705 | 37.73 → 34.99 |
| 4K crossing | 600 | 52.52% → 52.52% | 38.00% → 38.00% | 415 → 415 | 16.67 → 16.42 |
| Test-dev overpass | 146 | 39.78% → 39.78% | 78.18% → 78.18% | 4,202 → 4,202 | 18.69 → 19.75 |
| Test-dev roundabout | 160 | 46.09% → 46.09% | 31.83% → 31.83% | 248 → 248 | 40.84 → 38.74 |
| Fresh test-dev night intersection | 120 | 51.57% → 51.57% | 69.40% → 69.40% | 1,510 → 1,510 | 35.95 → 32.50 |

## Track 26 in the 4K crossing

| Visibility | Labeled appearances | Matches |
|---|---:|---:|
| Heavy, frames 301–445 | 145 | 0 → 0 |
| Unoccluded, frames 446–600 | 155 | 10 → 10 |

The heavy window labels the same person behind the roadside cabinet. On sampled frames, target-centered crops at several scales gave no match at IoU ≥ 0.50 using the installed EdgeFirst, COCO YOLOv8n, or VisDrone YOLO11n detector. The green rectangle in the crops is the VisDrone annotation.

[Track 26 source crops](track26-crops.png) · [4K per-appearance scores](uav0000268_05773_v/labeled-people.csv) · [Human-labeled holdout results](uav0000120_04775_v/labeled-people.csv) · [Paired metrics](metrics.json)

## Throughput changes

The 4K path runs its regular views over up to three CPU inference streams on supported OpenVINO hosts and consumes outputs in the original crop order. The inference probe compared the same input crops and observed identical model outputs. Median time for three model calls in the crop probe was 230.1 → 136.7 ms. This probe covers model calls alone.

The optional detail crop skips inference when no regular-view person box can possibly overlap a valid detail box enough to corroborate it. Pairwise IoU avoids two-coordinate temporaries, and the renderer checks pill positions on demand while retaining their order.

Two warmed pipelines alternated execution order on each frame with independent tracker state. Each JPEG was decoded once and copied to both pipelines before timing. These rates exclude decoding. Both used the same sequential model for normal inference, and the candidate used a separate compiled model for its parallel 4K views.

| Clip | Frames | CPU FPS | Frames with different rendered pixels |
|---|---:|---:|---:|
| 4K crossing | 600 | 8.37 → 10.62 | 0 |
| Original road | 275 | 15.74 → 15.90 | 0 |
| Night crossing | 349 | 6.02 → 5.81 | 0 |

[Frame-matched timing samples](timing-interleaved.json)

The frame-matched 4K speedup did not carry over to the replay with decoding. Original-road timing also varied by method. The night replay gained 0.32 FPS, and the frame-matched night repeat lost 0.21 FPS.

## Reproduce

Prepare the [nine previous clips](../visdrone-heartbeat-release/README.md) and add `uav0000120_04775_v` frames 1–120 and its annotations. [Pinned MOT test-dev mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-test-dev/VisDrone2019-MOT-test-dev)

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-occlusion-throughput').Path
$scratch = Join-Path $env:LOCALAPPDATA ('gs-occlusion-baseline-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
python -m benchmarks.compare_visdrone --baseline-version heartbeat-release --baseline-source "$scratch/backend/edge_pipeline.py" --baseline-detector "$scratch/backend/aerial_detector.py" --include-testdev-night-intersection --candidate-backend edgefirst-yolov8s-openvino-int8-cpu --cache "$env:LOCALAPPDATA/GarudaSense/verification-heartbeat/cache" --output "$scratch/paired"
```
