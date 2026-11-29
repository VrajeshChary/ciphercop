"""Build the CPU aerial detector from the pinned EdgeFirst YOLOv8s ONNX export."""
import argparse
import hashlib
from pathlib import Path

import cv2
import numpy as np

from benchmarks.export_aerial_cpu import calibration_images


def calibration_input(frame):
    h, w = frame.shape[:2]
    scale = min(1344 / w, 768 / h)
    nw, nh = round(w * scale), round(h * scale)
    left, top = (1344 - nw) // 2, (768 - nh) // 2
    image = cv2.copyMakeBorder(cv2.resize(frame, (nw, nh)), top, 768-nh-top,
                               left, 1344-nw-left, cv2.BORDER_CONSTANT, value=(114, 114, 114))
    return (image[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255).astype(np.float16)


def resize_detection_grid(model, width, height):
    """Rebuild the source graph's normalized YOLO grid and distribution-head reshape constants."""
    import openvino as ov
    centers, cells = [], []
    for stride in (8, 16, 32):
        x, y = np.meshgrid(np.arange(width // stride) + .5, np.arange(height // stride) + .5)
        grid = np.stack((x, y)).reshape(2, -1)
        step = (stride / np.array([width, height], np.float32))[:, None]
        centers.append(grid * step)
        cells.append(np.broadcast_to(step, grid.shape))
    centers = np.concatenate(centers, axis=1)[None]
    cells = np.tile(np.concatenate(cells, axis=1), (2, 1))[None]
    for node in model.get_ops():
        if node.get_type_name() != "Constant":
            continue
        value = node.get_data()
        if node.friendly_name == "/model.22/Mul_1_output_0":
            updated = centers
        elif node.friendly_name == "/model.22/Constant_24_output_0":
            updated = cells
        elif value.dtype == np.int64 and value.size <= 5 and np.any(value == 21168):
            updated = np.where(value == 21168, centers.shape[-1], value)
        else:
            continue
        node.output(0).replace(ov.opset13.constant(updated.astype(value.dtype)).output(0))
    model.get_parameters()[0].set_partial_shape(ov.PartialShape([1, height, width, 3]))
    model.validate_nodes_and_infer_types()


def main():
    import nncf
    import openvino as ov
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--output", type=Path, default=Path("models/edgefirst_yolov8s_int8"))
    parser.add_argument("--media", type=Path, default=Path("backend/media"))
    args = parser.parse_args()
    digest = "f08460b052bf20598a01ee116f08f32e0eb31bc99c94fe38ee7efd44f5e4ea4e"
    if hashlib.sha256(args.weights.read_bytes()).hexdigest() != digest:
        raise ValueError("Expected pinned 1344x768 EdgeFirst YOLOv8s FP16 ONNX weights")
    model = ov.Core().read_model(args.weights)
    frames = list(calibration_images(args.media))
    model = nncf.quantize(model, nncf.Dataset(frames, calibration_input), subset_size=len(frames),
                          preset=nncf.QuantizationPreset.MIXED, ignored_scope=nncf.IgnoredScope(types=["Sigmoid"]))
    # Keep fractional coordinates in the box decoder. Rounding the corners to
    # INT8 bins can move a small person's box below the evaluation IoU threshold.
    for node in model.get_ops():
        name = node.friendly_name
        if (node.get_type_name() == "FakeQuantize" and name.startswith("/model.22/")
                and not name.startswith(("/model.22/cv2.", "/model.22/cv3."))):
            node.output(0).replace(node.input_value(0))
    prep = ov.preprocess.PrePostProcessor(model)
    inp = prep.input()
    inp.tensor().set_element_type(ov.Type.u8).set_layout(ov.Layout("NHWC")).set_color_format(ov.preprocess.ColorFormat.BGR)
    inp.model().set_layout(ov.Layout("NCHW"))
    inp.preprocess().convert_color(ov.preprocess.ColorFormat.RGB).convert_element_type(ov.Type.f32).scale(255.)
    prep.output().tensor().set_element_type(ov.Type.f32)
    model = prep.build()
    resize_detection_grid(model, 1152, 640)
    args.output.mkdir(parents=True, exist_ok=True)
    ov.save_model(model, args.output / "detector.xml")


if __name__ == "__main__":
    main()
