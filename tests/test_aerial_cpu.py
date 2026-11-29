from unittest.mock import Mock

import numpy as np
import torch
from ultralytics.engine.results import Results

from backend.edge_pipeline import RealVideoCVPipeline


def test_aerial_thresholds_and_cpu_fallback(tmp_path):
    pipe = RealVideoCVPipeline(str(tmp_path / "missing.mp4"), str(tmp_path / "no-model.pt"))
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    rows = [
        [2, 2, 17, 29, 0.15, 0],    # A small person
        [2, 2, 30, 42, 0.15, 0],    # Exactly 40 px tall
        [2, 2, 20, 20, 0.15, 2],    # Small vehicle
        [2, 2, 32, 52, 0.35, 0],
    ]
    result = Results(image, "test", {0: "person", 2: "car"}, boxes=torch.tensor(rows))
    accelerated = Mock(return_value=[result])
    pipe.aerial_cpu_model = accelerated
    pipe.yolo_model = Mock(return_value=[])
    boxes = pipe.detect_pedestrians(image)
    assert [det["h"] for det in boxes] == [27, 50]
    assert pipe.detector_backend == "yolov8-openvino-int8-cpu"
    assert accelerated.call_args.kwargs["device"] == "intel:cpu"

    accelerated.side_effect = RuntimeError("unsupported CPU plugin")
    assert pipe.detect_pedestrians(image) == []
    assert pipe.yolo_model.call_args.args[0] is image
    assert pipe.yolo_model.call_args.kwargs["imgsz"] == 960
    assert pipe.detector_backend == "yolov8" and pipe.aerial_cpu_model is None
    pipe.detect_pedestrians(image[:240, :320])
    assert pipe.yolo_model.call_args.kwargs["imgsz"] == 480
