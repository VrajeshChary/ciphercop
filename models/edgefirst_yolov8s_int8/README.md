# GarudaSense aerial person detector

The shipped OpenVINO model derives from Au-Zone Technologies' EdgeFirst VisDrone YOLOv8s, the 1344 × 768 FP16 ONNX release at revision `fe0657ddd8a2f678e5596e15efb9189aac198d1b`. The upstream card identifies the weights as AGPL-3.0 and credits the AISKYEYE team at Tianjin University for the VisDrone data. The card documents separate terms for its evaluation results and metadata. [Upstream model card](https://huggingface.co/EdgeFirst/visdrone-yolov8-det/blob/fe0657ddd8a2f678e5596e15efb9189aac198d1b/README.md)

GarudaSense quantizes the convolutional detector, keeps box decoding in floating point and rebuilds its detection grid for a 1152 × 640 input. Full detector passes alternate the orientation of the letterboxed image and restore boxes to source coordinates. Camera-relative motion and overlapping person proposals relax the confidence cutoff. For up to two frames after each pass, optical flow estimates displacement and a 7 × 7 grid checks the current image patch against the preceding patch. A correlation below 0.55 drops the proposal. Only previously accepted people can be counted on these frames. A newly entering person may wait up to two frames for detection. Source changes, hard cuts and loss of all proposals trigger a fresh detector pass. The runtime uses a local OpenVINO CPU model.

The export uses 32 early basketball frames and 26 frames from the two bundled unlabeled videos for quantization calibration. Download the pinned source ONNX and run the command below with OpenVINO and NNCF installed. The exporter verifies the source digest before use. [Pinned source ONNX](https://huggingface.co/EdgeFirst/visdrone-yolov8-det/blob/fe0657ddd8a2f678e5596e15efb9189aac198d1b/1344x768/onnx/visdrone-yolov8s-det-fp16-1344x768.onnx)

```powershell
python -m benchmarks.export_edgefirst path/to/visdrone-yolov8s-det-fp16-1344x768.onnx
```
