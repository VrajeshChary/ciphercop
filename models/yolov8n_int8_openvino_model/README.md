# GarudaSense aerial CPU detector

This OpenVINO IR is a quantized export of the project's Ultralytics YOLOv8n COCO weights. `source-sha256.txt` identifies the original weights. The source model is distributed under the Ultralytics AGPL-3.0 license recorded in `metadata.yaml`. [Ultralytics model information](https://docs.ultralytics.com/models/yolov8/)

On high-resolution frames (long edge at least 960 pixels), the CPU plugin processes each frame at a 1536-pixel inference size. Small predicted person boxes (source height below 40 pixels) use a 0.12 confidence cutoff. Other detections use 0.25. These cutoffs govern which boxes are returned. They do not measure the probability that a person has been correctly identified. The evaluation defines a small *ground-truth* person as under 32 pixels tall.

On lower-resolution input, GarudaSense uses its existing 480-pixel PyTorch path. An unavailable or incompatible CPU runtime uses the previous PyTorch settings. The live packet's `crowd.detector_backend` identifies the engine that processed that frame. Custom weights and explicit inference-size overrides use the supplied PyTorch model.

## Rebuild the IR

The release used OpenVINO 2026.4.1, NNCF 3.4.0, Ultralytics 8.4.21 and PyTorch 2.10.0+cpu. The calibration set contains 58 unlabeled frames: 32 from the first 64 frames of the basketball replay, 12 from the outdoor sample and 14 from the corridor sample. Calibration uses no urban-crossing frames. NNCF is an export-time dependency.

```powershell
python -m pip install "nncf==3.4.0"
python -m benchmarks.export_aerial_cpu
```
