import numpy as np

from backend.aerial_support import AerialSupport


def test_weak_boxes_need_consecutive_evidence_and_cannot_be_replayed():
    state = AerialSupport()
    frame = np.zeros((64, 128, 3), dtype=np.uint8)
    box = np.array([[20, 10, 35, 40, .30, 1]], dtype=np.float32)
    assert state.input_size(frame) == 1280
    assert len(state.select(box)) == 0
    assert state.input_size(frame) == 960
    selected = state.select(box)
    assert len(selected) == 1 and selected[0, 5] == 0
    assert len(state.select(np.empty((0, 6), dtype=np.float32))) == 0
    assert len(state.select(box)) == 0
    assert state.input_size(255 - frame) == 1280
    assert len(state.select(box)) == 0
    state.reset()
    assert len(state.select(box)) == 0


def test_support_is_one_to_one_and_vehicles_do_not_confirm_people():
    state = AerialSupport()
    person = [10, 10, 30, 38, .31, 0]
    car = [60, 10, 80, 38, .65, 3]
    state.select(np.array([person, car], np.float32))
    result = state.select(np.array([person, [12, 11, 32, 39, .31, 1], car,
                                    [60, 10, 80, 38, .31, 0]], np.float32))
    assert result[:, 5].tolist() == [0, 2]


def test_strong_boxes_pass_immediately_without_changing_geometry_or_confidence():
    state = AerialSupport()
    rows = np.array([[10, 10, 30, 80, .55, 1]], np.float32)
    result = state.select(rows)
    np.testing.assert_array_equal(result[:, :5], rows[:, :5])
