import numpy as np
import cv2

from backend.aerial_detector import AerialPersonDetector
from backend.edge_pipeline import _FrameLabels, blur_non_target_bystanders


def state():
    detector = AerialPersonDetector.__new__(AerialPersonDetector)
    detector.reset()
    return detector


def test_motion_aligns_people_across_frames_without_replaying_missing_boxes():
    detector = state()
    random = np.random.default_rng(7)
    patch = random.integers(0, 255, (24, 16), dtype=np.uint8)
    first = np.zeros((80, 100), dtype=np.uint8)
    second = first.copy()
    first[28:52, 25:41] = patch
    second[28:52, 35:51] = patch
    detection = np.array([[50, 56, 82, 104, .54, 0]], np.float32)
    assert len(detector.select(detection, first)) == 0
    moved = detection.copy()
    moved[:, [0, 2]] += 20
    accepted = detector.select(moved, second)
    assert len(accepted) == 1 and abs(accepted[0, 0] - 70) < 3
    assert not len(detector.select(np.empty((0, 6), np.float32), second))
    assert not len(detector.select(moved, second))


def test_reset_clears_motion_and_vehicles_cannot_confirm_people():
    detector = state()
    gray = np.zeros((80, 100), np.uint8)
    vehicle = np.array([[20, 10, 40, 60, .7, 3]], np.float32)
    assert detector.select(vehicle, gray)[0, 5] == 2
    weak = np.array([[20, 10, 40, 60, .5, 1]], np.float32)
    assert not len(detector.select(weak, gray))
    detector.reset()
    assert not len(detector.select(weak, gray))


def test_small_box_calibration_leaves_image_evidence_and_large_boxes_intact():
    detector = state()
    gray = np.zeros((80, 100), np.uint8)
    rows = np.array([[10, 10, 30, 40, .9, 0], [60, 10, 80, 50, .9, 1]], np.float32)
    found = detector.select(rows, gray)
    np.testing.assert_array_equal(detector.previous, rows)
    widths_heights = found[:, 2:4] - found[:, :2]
    np.testing.assert_allclose(widths_heights, [[28.84, 29.355], [20.6, 41.2]], atol=.001)
    np.testing.assert_allclose((found[:, :2] + found[:, 2:4]) / 2, [[20, 25], [70, 30]])


def test_between_detector_passes_requires_current_pixels_and_refreshes_after_two_frames():
    detector = state()
    frame = np.zeros((120, 180, 3), dtype=np.uint8)
    frame[30:70, 40:72] = np.random.default_rng(9).integers(0, 256, (40, 32, 3), dtype=np.uint8)
    rows = np.array([[40, 30, 72, 70, .85, 0]], np.float32)
    detector.proposals = lambda _: rows.copy()
    for method in ("detector", "optical_flow_and_patch_check", "optical_flow_and_patch_check", "detector"):
        assert len(detector.detect(frame)) == 1
        assert detector.method == method
    blank = np.zeros_like(frame)
    assert not len(detector.detect(blank))
    assert detector.method == "optical_flow_and_patch_check"


def test_tiled_refresh_retains_current_evidence_only_outside_the_scanned_region():
    detector = state()
    detector.tiled = True
    gray = np.zeros((80, 100), np.uint8)
    gray[20:46, 16:36] = np.random.default_rng(19).integers(0, 255, (26, 20), np.uint8)
    person = np.array([[32, 40, 72, 92, .9, 0]], np.float32)
    empty = np.empty((0, 6), np.float32)
    other_band = np.array([[90, 0, 200, 160]])
    own_band = np.array([[0, 0, 90, 160]])
    assert len(detector.select(person, gray)) == 1
    assert len(detector._select_tiled(empty, other_band, gray.copy())) == 1
    assert not len(detector._select_tiled(empty, own_band, gray.copy()))

    assert len(detector.select(person, gray)) == 1
    assert not len(detector._select_tiled(empty, other_band, np.zeros_like(gray)))


def test_detail_crop_skips_only_when_no_regular_box_can_corroborate_it():
    crop = (100, 100, 200, 200)
    boxes = np.array([[15, 15, 35, 55], [80, 110, 110, 135], [100, 100, 195, 195]], np.float32)
    assert not AerialPersonDetector._can_confirm_detail(boxes, crop)

    # A box crossing the crop boundary can still corroborate a fully contained detail.
    plausible = np.array([[95, 110, 115, 135]], np.float32)
    assert AerialPersonDetector._can_confirm_detail(plausible, crop)


def test_uhd_calibration_widens_only_supported_upright_boxes_below_the_width_gate():
    detector = state()
    detector.tiled = True
    gray = np.zeros((80, 100), np.uint8)
    rows = np.array([[10, 10, 20, 42, .8, 0], [40, 10, 47, 42, .8, 0],
                     [60, 10, 75, 42, .8, 0], [84, 10, 94, 42, .4, 0]], np.float32)
    found = detector.select(rows, gray)
    widths = found[:, 2] - found[:, 0]
    np.testing.assert_allclose(widths, [15.04, 7, 15, 10], atol=.001)


def test_uhd_subpixel_box_stays_visible_after_translation():
    detector = state()
    detector.tiled = True
    gray = np.zeros((80, 100), np.uint8)
    rows = np.array([[10.2, 10, 22.1, 42, .8, 0], [40.2, 10, 52.1, 42, .4, 0]], np.float32)
    found = detector.select(rows, gray)
    translated = found + np.array([.85, 0, .85, 0, 0, 0], np.float32)
    widths = translated[:, 2].astype(int) - translated[:, 0].astype(int)
    assert widths[0] >= 12 and widths[1] == 11


def test_uhd_weak_refresh_requires_a_recent_strong_track_and_current_proposal():
    detector = state()
    detector.tiled = True
    gray = np.zeros((80, 100), np.uint8)
    strong = np.array([[10, 10, 22, 42, .65, 0]], np.float32)
    weak = np.array([[10, 12, 20, 41, .08, 0]], np.float32)
    assert len(detector.select(strong, gray)) == 1
    assert len(detector.select(weak, gray)) == 1
    assert len(detector.select(weak, gray)) == 0
    assert len(detector.select(np.empty((0, 6), np.float32), gray)) == 0


def test_tiled_resize_preserves_padding_and_mirrored_pixels():
    detector = state()
    detector.width, detector.height = 64, 64
    frame = np.random.default_rng(5).integers(0, 256, (29, 83, 3), dtype=np.uint8)
    for mirror in (False, True):
        detector.mirror = mirror
        detector.tiled = False
        expected, geometry = detector._prepare_input(frame)
        detector.tiled = True
        actual, tiled_geometry = detector._prepare_input(frame)
        assert geometry == tiled_geometry
        np.testing.assert_array_equal(actual, expected)


def test_cached_mask_kernels_match_the_previous_privacy_blur():
    frame = np.random.default_rng(15).integers(0, 256, (100, 100, 3), dtype=np.uint8)
    expected = frame.copy()
    expected[10:46, 15:45] = cv2.GaussianBlur(frame[10:46, 15:45], (31, 31), 12)
    actual = blur_non_target_bystanders(frame, [(15, 10, 45, 90, False)])
    np.testing.assert_allclose(actual, expected, atol=2)


def test_live_labels_clamp_and_separate_pills_at_frame_edges():
    labels = _FrameLabels((480, 854, 3))
    boxes = [(0, 0, 17, 20)] * 3 + [(842, 465, 854, 480)] * 3
    placements = [labels.place((f"ID #{i}", "0.87"), box) for i, box in enumerate(boxes)]
    assert all(placement is not None for placement in placements)
    for i, (left, top, right, bottom) in enumerate(placements):
        assert 4 <= left < right <= 850
        assert 4 <= top < bottom <= 476
        for x1, y1, x2, y2 in placements[:i]:
            assert right <= x1 or x2 <= left or bottom <= y1 or y2 <= top


def test_live_label_pill_blends_dark_backing_on_bright_and_dark_frames():
    labels = _FrameLabels((480, 854, 3))
    left, top, right, bottom = labels.place(("BREACH 3.2s",), (0, 0, 17, 20), inside=True)
    for level in (255, 35):
        frame = np.full((480, 854, 3), level, dtype=np.uint8)
        labels.draw(frame)
        assert np.all(frame[0, :] == level)
        roi = frame[top:bottom, left:right]
        assert np.median(roi) < 85
        text_interior = roi[2:-2, 5:-5]
        assert np.count_nonzero(text_interior > 230) > 25

    confidence_labels = _FrameLabels((480, 854, 3))
    left, top, right, bottom = confidence_labels.place(("ID #14", "0.87"), (0, 0, 17, 20))
    frame = np.zeros((480, 854, 3), dtype=np.uint8)
    confidence_labels.draw(frame)
    id_width = cv2.getTextSize("ID #14", cv2.FONT_HERSHEY_SIMPLEX, confidence_labels.font_scale, 1)[0][0]
    assert np.count_nonzero(frame[top:bottom, left + 15 + id_width:right - 5] > 205) > 10
