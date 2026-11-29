# Stable 4K decoder and visible-person recovery

The EdgeFirst CPU graph now evaluates the decoder's 16 weighted distances directly. The original 1×1 convolution could give different box coordinates across OpenVINO compiles while producing the same class scores. Single-request inference and the three-stream tiled path use the same stabilized graph. Outputs agreed byte-for-byte across eight compiles and four crops from the 4K crossing. [Output digests](evidence/compiled-stability.json)

The 4K tile preprocessor writes resized crops into the padded input directly. The tracker also keeps narrow, high-confidence proposals from flickering at the integer width threshold. A weak current proposal can sustain a recent strong match for one detector refresh when shape and motion-aligned overlap support it. Each intervening frame still requires image patch verification.

## Eleven-clip results

Both versions processed 2,887 labeled frames each. The frozen baseline reproduced all previous release counts, subgroups and per-annotation outcomes, including the 4K crossing. The candidate changed only the five track 26 annotations listed below. This sweep ran the frozen suite first and the candidate suite second. Early baseline clips overlapped with diagnostic work, so the reported FPS is observed wall time and the large gains on those clips have that confound.

| Clip | Frames | Precision | Recall | False positives | Replay FPS |
|---|---:|---:|---:|---:|---:|
| Basketball court | 400 | 83.80% → 83.80% | 79.50% → 79.50% | 3,058 → 3,058 | 12.04 → 13.98 |
| Original road | 275 | 67.56% → 67.56% | 58.84% → 58.84% | 1,549 → 1,549 | 11.04 → 15.26 |
| Third crossing | 233 | 65.96% → 65.96% | 79.05% → 79.05% | 3,793 → 3,793 | 6.32 → 9.78 |
| Fourth crossing | 184 | 29.18% → 29.18% | 65.17% → 65.17% | 954 → 954 | 17.01 → 16.98 |
| Night crossing | 349 | 58.83% → 58.83% | 64.56% → 64.56% | 4,369 → 4,369 | 7.32 → 10.30 |
| Intersection | 300 | 11.58% → 11.58% | 70.80% → 70.80% | 3,705 → 3,705 | 14.94 → 14.21 |
| 4K crossing | 600 | 52.68% → 52.95% | 38.25% → 38.66% | 415 → 415 | 10.64 → 9.71 |
| Test-dev overpass | 146 | 39.78% → 39.78% | 78.18% → 78.18% | 4,202 → 4,202 | 10.70 → 11.99 |
| Test-dev roundabout | 160 | 46.09% → 46.09% | 31.83% → 31.83% | 248 → 248 | 24.41 → 28.69 |
| Test-dev night intersection | 120 | 51.57% → 51.57% | 69.40% → 69.40% | 1,510 → 1,510 | 16.43 → 20.88 |
| Test-dev avenue | 120 | 58.55% → 58.55% | 12.99% → 12.99% | 206 → 206 | 22.24 → 26.73 |

[Full metrics and per-scene records](metrics.json) · [Python test output](evidence/pytest.log)

## Reverse-order timing

| Clip | Frozen FPS | Candidate FPS | Accuracy check |
|---|---:|---:|---|
| 4K crossing | Excluded | 9.11 | Candidate reproduced all 1,208 annotation outcomes from its main run (467 TP, 415 FP, 741 FN). Frozen version failed with 0 TP and 939 FP. |
| Night crossing | 12.23 | 12.15 | Both versions reproduced every annotation outcome. |

The valid 4K pair slowed from 10.64 to 9.71 FPS. The reverse-order night pair was within 0.08 FPS, so it did not confirm the main sweep's apparent speed improvement. CPU scheduling, core pinning, thread counts and a matrix form of the decoder were tested on repeated real 4K crops. The fastest settings varied across passes and none established a repeatable end-to-end gain. The implementation uses the explicit weighted reduction and the existing request configuration. [Full reversed results](evidence/reversed/metrics.json) · [CPU scheduling experiment](evidence/scheduling-pilot.jsonl) · [Matrix experiment](evidence/matrix-pilot.json)

## Track 26

The final 4K runs raised unoccluded track 26 matches from 13/155 to 18/155. New matches occurred on frames 473, 499–501 and 521. Frames 473 and 521 had already accepted boxes, but subpixel motion could make their integer width fall below the reporting threshold. At frame 499 the current detector gave a weak box where the previous detector pass had a strong, accepted track. When the current evidence disappears, the tracker drops the box. The trace found no overlapping regular person proposal on the 145 heavily occluded frames inspected. The roadside cabinet hides most of the target during that interval. [Original crops with annotation boxes](evidence/track26-source.png)

## Reproduce the eleven-clip comparison

The clips, frame ranges and original annotation files match the [preceding benchmark](../visdrone-replay-recovery/README.md). Precision and recall use one-to-one person-box matching at IoU ≥ 0.50 and the existing ignored-region rules. Replay FPS measures elapsed pipeline processing including decoding, detection, motion analysis, masking and drawing. It excludes JPEG encoding and WebSocket delivery.

```powershell
$report = (Resolve-Path 'deliverables/verification/visdrone-stable-4k').Path
$frozen = Join-Path $env:LOCALAPPDATA ('gs-4k-baseline-' + [guid]::NewGuid())
New-Item -ItemType Directory "$frozen/backend" -Force | Out-Null
Copy-Item backend/edge_pipeline.py,backend/aerial_detector.py "$frozen/backend"
git -C $frozen apply --no-index --ignore-space-change "$report/restore-baseline.patch"
python -m benchmarks.compare_visdrone --baseline-version replay-recovery --baseline-source "$frozen/backend/edge_pipeline.py" --baseline-detector "$frozen/backend/aerial_detector.py" --candidate-backend edgefirst-yolov8s-openvino-int8-cpu --include-testdev-avenue --cache "$env:LOCALAPPDATA/GarudaSense/verification-heartbeat/cache" --output "$frozen/paired"
```

The frozen implementation can still produce the intermittent 4K failure. Check its observed counts against the prior valid release (462 TP, 415 FP, 746 FN) before using its timing as a comparable baseline.
