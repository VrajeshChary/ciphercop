# Replay throughput and visible-person recovery

Both versions processed the ten established clips and a held-out avenue crossing (`uav0000188_00000_v`, frames 1–120). The held-out clip was chosen from its first-frame preview. The suite scored 2,887 labeled frames per version. The frozen baseline reproduced the preceding release’s accuracy on all ten established clips.

Precision and recall use one-to-one matching at IoU ≥ 0.50 and the existing VisDrone ignored-region rules. Replay FPS includes decoding, detection, motion analysis, masking, and drawing. JPEG encoding and network transmission are outside this measurement.

| Clip | Frames | Precision | Recall | False positives | Replay FPS |
|---|---:|---:|---:|---:|---:|
| Basketball court | 400 | 83.80% → 83.80% | 79.50% → 79.50% | 3,058 → 3,058 | 15.09 → 15.66 |
| Original road | 275 | 67.56% → 67.56% | 58.84% → 58.84% | 1,549 → 1,549 | 14.84 → 18.93 |
| Third crossing | 233 | 65.96% → 65.96% | 79.05% → 79.05% | 3,793 → 3,793 | 8.92 → 10.24 |
| Fourth crossing | 184 | 29.18% → 29.18% | 65.17% → 65.17% | 954 → 954 | 24.29 → 19.65 |
| Night crossing | 349 | 58.83% → 58.83% | 64.56% → 64.56% | 4,369 → 4,369 | 9.02 → 8.42 |
| Intersection | 300 | 11.58% → 11.58% | 70.80% → 70.80% | 3,705 → 3,705 | 15.86 → 14.79 |
| 4K crossing | 600 | 52.52% → 52.68% | 38.00% → 38.25% | 415 → 415 | 11.11 → 11.32 |
| Test-dev overpass | 146 | 39.78% → 39.78% | 78.18% → 78.18% | 4,202 → 4,202 | 7.63 → 8.45 |
| Test-dev roundabout | 160 | 46.09% → 46.09% | 31.83% → 31.83% | 248 → 248 | 23.90 → 19.65 |
| Test-dev night intersection | 120 | 51.57% → 51.57% | 69.40% → 69.40% | 1,510 → 1,510 | 13.91 → 16.85 |
| Fresh test-dev avenue | 120 | 58.55% → 58.55% | 12.99% → 12.99% | 206 → 206 | 25.17 → 21.87 |

## Track 26

Track 26 is the VisDrone annotation ID. Heavily occluded matches were **0 → 0 of 145**, and unoccluded matches were **10 → 13 of 155**. New matches occurred on frames 496, 497, 498. The recorded detections come from current image proposals. The width calibration applies to supported upright proposals that would otherwise be rejected as too narrow.

[4K per-appearance results](uav0000268_05773_v/labeled-people.csv) · [Source crops and cabinet occlusion](../visdrone-occlusion-throughput/track26-crops.png) · [Held-out crossing annotations](uav0000188_00000_v/labeled-people.csv) · [All paired metrics](metrics.json) · [Visual examples](examples.png)

## Replay timing by run order

Tracking, preview, and crowd-motion preprocessing share a downsample where the preview needs one. The tracker retains its sampling scale. The preview and crowd-motion sampling can change on supported resolutions. Replay with no watchlist or geofence skips unused per-box sharpness calculations. Regular 4K inputs launch as soon as each crop is ready.

| Clip | Suite FPS | Reversed order FPS | Combined FPS |
|---|---:|---:|---:|
| Original road | 14.84 → 18.93 | 15.30 → 21.11 | 15.07 → 19.96 |
| Night crossing | 9.02 → 8.42 | 9.47 → 10.94 | 9.24 → 9.51 |

Combined FPS divides total frames by total processing time across the two execution orders. The 4K replay gained 0.21 FPS in the suite. No 4K timing repeat reproduced both profiles’ label outcomes. The first repeat disagreed on the baseline, the second disagreed on the candidate, and a direct-process attempt stopped when the baseline again disagreed. The checked runs closed the warmed capture before reopening and compared sampled decoded pixels to a separate source read. The cause of the inconsistent detections remains unresolved. 4K has one valid replay timing pair.

[First excluded 4K repeat](reversed/uav0000268_05773_v/metrics.json) · [Second excluded 4K repeat](checked-reversed-4k/metrics.json) · [Direct-process baseline mismatch](direct-reversed-4k/before.json) · [Sampled-decode check](check-replay-input.patch) · [Reversed road metrics](reversed/uav0000339_00001_v/metrics.json) · [Reversed night metrics](reversed/uav0000117_02622_v/metrics.json)

## Reproduce

Prepare the [ten established clips](../visdrone-occlusion-throughput/README.md) and add `uav0000188_00000_v` frames 1–120 with the original annotations. [Pinned test-dev mirror](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/46a3dc80661a98deb796d886fef52042190ffbf1/VisDrone2019-MOT-test-dev/VisDrone2019-MOT-test-dev)

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-replay-recovery').Path
$scratch = Join-Path $env:LOCALAPPDATA ('gs-replay-baseline-' + [guid]::NewGuid())
New-Item -ItemType Directory "$scratch/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$scratch/backend"
git -C $scratch apply --no-index --ignore-space-change "$report/restore-baseline.patch"
$profile = @("--baseline-version", "occlusion-throughput", "--baseline-source", "$scratch/backend/edge_pipeline.py", "--baseline-detector", "$scratch/backend/aerial_detector.py", "--include-testdev-avenue", "--candidate-backend", "edgefirst-yolov8s-openvino-int8-cpu", "--cache", "$env:LOCALAPPDATA/GarudaSense/verification-heartbeat/cache")
python -m benchmarks.compare_visdrone @profile --output "$scratch/paired"
foreach ($scene in @("uav0000268_05773_v", "uav0000339_00001_v", "uav0000117_02622_v")) {
  python -m benchmarks.compare_visdrone @profile --only-scene $scene --output "$scratch/reversed/$scene"
}
```
