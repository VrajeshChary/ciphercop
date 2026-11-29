import numpy as np

from benchmarks.visdrone import score


def test_duplicate_is_false_positive_and_ignore_region_is_excluded():
    labels = np.array([[1, 7, 1, 1, 20, 20, 1, 1, 0, 0]])
    ignored = np.array([[1, -1, 50, 50, 80, 80, 0, 0, 0, 0]])
    boxes = [(1, 1, 21, 21), (2, 2, 21, 21), (60, 60, 75, 75)]
    detections = [dict(cls_id=0, conf=0.9, bbox=box) for box in boxes]
    assert score(detections, labels, ignored) == ({0}, 1)
