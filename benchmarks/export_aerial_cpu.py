"""Export a GarudaSense CPU model from the shipped YOLOv8n or pinned VisDrone YOLO11n weights.

Requires OpenVINO and NNCF at export time. Calibration reads only frames 1..64
of the basketball AVI, plus the two bundled unlabeled surveillance samples.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import tempfile

import cv2
import numpy as np


VISDRONE_SHA256 = "625d0d5521024e936171b12e83b47b39ee219269d26c38dea455dda87c83311a"


def prepare_detector(weights, temp):
    from ultralytics import YOLO
    if weights.suffix != ".safetensors":
        local = Path(temp)/weights.name
        shutil.copyfile(weights, local)
        return YOLO(str(local)), local, 22
    if hashlib.sha256(weights.read_bytes()).hexdigest() != VISDRONE_SHA256:
        raise ValueError("Expected the pinned VisDrone YOLO11n tensor checkpoint")
    from safetensors.torch import load_file
    from ultralytics.nn.tasks import DetectionModel
    import torch
    model = DetectionModel("yolo11n.yaml", nc=11, verbose=False)
    model.load_state_dict(load_file(str(weights)), strict=True)
    model.names = dict(enumerate(("pedestrian", "people", "bicycle", "car", "van", "truck",
                                  "tricycle", "awning-tricycle", "bus", "motor", "others")))
    local = Path(temp)/"visdrone11n.pt"
    torch.save({"model": model.eval()}, local)
    return YOLO(str(local)), local, 23


def calibration_images(media):
    sources = [
        ("VisDrone-val-uav0000086_00000_v.avi", range(0, 64, 2)),
        ("surveillance_sample_1.mp4", range(0, 600, 50)),
        ("surveillance_sample_2.mp4", range(0, 700, 50)),
    ]
    for name, indices in sources:
        cap = cv2.VideoCapture(str(media/name))
        try:
            for idx in indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ok, image = cap.read()
                if not ok:
                    raise ValueError(f"Cannot decode {name} frame {idx+1}")
                yield image
        finally:
            cap.release()


def main():
    import nncf
    import openvino as ov
    from ultralytics.data.augment import LetterBox

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, default=Path("models/yolov8n.pt"))
    parser.add_argument("--media", type=Path, default=Path("backend/media"))
    parser.add_argument("--output", type=Path, default=Path("models/yolov8n_int8_openvino_model"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        detector, local, head = prepare_detector(args.weights, temp)
        directory = Path(detector.export(format="openvino", dynamic=True, imgsz=960, device="cpu"))
        model = ov.Core().read_model(directory/(local.stem+".xml"))
        transform = LetterBox(new_shape=(1280, 1280), auto=True, stride=32)

        def preprocess(image):
            rgb = transform(image=image)[:, :, ::-1].transpose(2, 0, 1)
            return np.ascontiguousarray(rgb[None], dtype=np.float32) / 255.0

        frames = list(calibration_images(args.media))
        # Retain floating-point box decoding and classification probabilities.
        excluded = nncf.IgnoredScope(patterns=[f".*model.{head}/.*/{op}" for op in ("Add", "Sub.*", "Mul.*", "Div.*")],
                                     types=["Sigmoid"], validate=False)
        quantized = nncf.quantize(model, nncf.Dataset(frames, preprocess), subset_size=len(frames),
                                  preset=nncf.QuantizationPreset.MIXED, ignored_scope=excluded)
        args.output.mkdir(parents=True, exist_ok=True)
        ov.save_model(quantized, args.output/(local.stem+".xml"))
        metadata = (directory/"metadata.yaml").read_text(encoding="utf-8")
        (args.output/"metadata.yaml").write_text(metadata.replace("int8: false", "int8: true"), encoding="utf-8")
        (args.output/"source-sha256.txt").write_text(hashlib.sha256(args.weights.read_bytes()).hexdigest()+"\n")


if __name__ == "__main__":
    main()
