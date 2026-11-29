from unittest.mock import Mock

import numpy as np
import pytest
import torch
from ultralytics.engine.results import Results

from backend.edge_pipeline import RealVideoCVPipeline, _tracking_image
from backend.aerial_detector import AerialPersonDetector


def test_uhd_reader_prefetches_tracking_pixels_in_frame_order(tmp_path):
    pipe = RealVideoCVPipeline(str(tmp_path / "missing.mp4"), str(tmp_path / "missing.pt"))
    pipe.aerial_person_detector = object()
    frame = np.zeros((1600, 3200, 3), dtype=np.uint8)
    frame[:, 700:920] = (32, 107, 240)
    pipe.cap = Mock()
    pipe.cap.read.side_effect = [(True, frame), (False, None)]
    pipe._start_reader()
    try:
        ok, original, tracking = pipe._frame_queue.get(timeout=5)
        assert ok and original is frame
        np.testing.assert_array_equal(tracking, _tracking_image(original))
        assert pipe._frame_queue.get(timeout=5) == (False, None, None)
    finally:
        pipe.close()


def test_box_decoder_replacement_preserves_weighted_distances():
    ov = pytest.importorskip("openvino")
    ops = ov.opset13
    probabilities = ops.parameter([1, 16, 4, 2], np.float32)
    weights = np.arange(16, dtype=np.float32).reshape(1, 16, 1, 1) * .975
    decoder = ops.convolution(probabilities, ops.constant(weights), [1, 1], [0, 0], [0, 0], [1, 1],
                              name="/model.22/dfl/conv/Conv")
    graph = ov.Model([decoder], [probabilities])

    AerialPersonDetector._stabilize_box_decoder(graph, ops)

    assert "Convolution" not in {node.get_type_name() for node in graph.get_ordered_ops()}
    samples = np.random.default_rng(42).random((1, 16, 4, 2), dtype=np.float32)
    samples /= samples.sum(axis=1, keepdims=True)
    expected = (samples * weights.reshape(1, 16, 1, 1)).sum(axis=1, keepdims=True)
    actual = ov.Core().compile_model(graph, "CPU")([samples])[0]
    np.testing.assert_allclose(actual, expected, rtol=1e-6)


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
