# GarudaSense aerial YOLO11n

This CPU inference model is an 8-bit OpenVINO export of Saumya Saksena's `dronefreak/visdrone-yolo11n`. The upstream model was fine-tuned on VisDrone2019-DET. Its card lists AGPL-3.0 and a noncommercial research-use restriction from the VisDrone dataset. The two GarudaSense MOT validation replays are regression fixtures. Disjointness from every scene in the upstream training corpus has not been established. [Pinned upstream model card](https://huggingface.co/dronefreak/visdrone-yolo11n/blob/52d387539a3eda826c5baa39cc1470ff7ac37701/README.md)

## Runtime behavior

The app combines the pedestrian and people categories into its person count and maps car to its existing vehicle category. It runs one detector pass per decoded HD frame. Input resolution alternates between 1280 and 960 pixels. A person detection can pass immediately at a confidence of 0.39 for a box under 40 source pixels tall or 0.48 for a larger box. Otherwise, current and previous detections must overlap at IoU ≥ 0.40. They are paired one-to-one, in descending IoU order. The geometric mean of their scores must reach 0.24 for a small current box or 0.28 for a larger one, with a current score of at least 0.12. This agreement is local to adjacent frames. The output geometry and score come from the current image.

Opening a source, restarting a replay, a resolution change or a detected hard cut clears the previous boxes. Missing models and unavailable OpenVINO CPU execution use the existing fallbacks. The dashboard displays the backend that processed the current frame.

## Rebuild

Download `model.safetensors` from the pinned revision below. The export checks its SHA-256 against `625d0d5521024e936171b12e83b47b39ee219269d26c38dea455dda87c83311a` and strictly matches the tensors to the YOLO11n architecture. Calibration uses 32 early basketball frames and 26 frames from the original unlabeled demo clips. Runtime inference uses the packaged XML and BIN offline. [Source tensors](https://huggingface.co/dronefreak/visdrone-yolo11n/blob/52d387539a3eda826c5baa39cc1470ff7ac37701/model.safetensors)

```powershell
python -m pip install "nncf==3.4.0" safetensors
python -m benchmarks.export_aerial_cpu --weights path/to/model.safetensors --output models/visdrone11n_int8_openvino_model
```
