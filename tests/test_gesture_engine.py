import math

from gesture_engine import GestureEngine, transpose_note


def make_landmarks(x=0.5, y=0.5, open_hand=True):
    points = [{"x": x, "y": y, "z": 0.0} for _ in range(21)]
    points[0] = {"x": x, "y": y + 0.16, "z": 0.0}
    points[5] = {"x": x - 0.06, "y": y + 0.04, "z": 0.0}
    points[9] = {"x": x, "y": y + 0.02, "z": 0.0}
    points[13] = {"x": x + 0.05, "y": y + 0.04, "z": 0.0}
    points[17] = {"x": x + 0.08, "y": y + 0.07, "z": 0.0}
    points[3] = {"x": x + 0.04, "y": y + 0.09, "z": 0.0}
    points[4] = {"x": x - 0.05 if open_hand else x + 0.02, "y": y + 0.05, "z": 0.0}
    for tip, pip, dx in ((8, 6, -0.04), (12, 10, 0.0), (16, 14, 0.04), (20, 18, 0.08)):
        points[pip] = {"x": x + dx, "y": y + 0.02, "z": 0.0}
        points[tip] = {"x": x + dx, "y": y - 0.12 if open_hand else y + 0.08, "z": 0.0}
    return points


def hand(label="Right", x=0.5, y=0.5, open_hand=True, index=0):
    return {"label": label, "index": index, "landmarks": make_landmarks(x, y, open_hand)}


def hand_with_index(label="Right", index_x=0.5, index_y=0.5, palm_x=0.5, palm_y=0.5, open_hand=True, index=0):
    item = hand(label, palm_x, palm_y, open_hand, index)
    item["landmarks"][8] = {"x": index_x, "y": index_y, "z": 0.0}
    return item


def hand_with_fingers(label="Right", x=0.5, y=0.5, fingers=None, index=0):
    fingers = fingers or {}
    item = hand(label, x, y, open_hand=False, index=index)
    landmarks = item["landmarks"]
    thumb_open = fingers.get("thumb", False)
    landmarks[3] = {"x": x + 0.02, "y": y + 0.04, "z": 0.0}
    thumb_x = x - 0.05 if label == "Right" and thumb_open else x + 0.05
    if label == "Left":
        thumb_x = x + 0.05 if thumb_open else x - 0.05
    landmarks[4] = {"x": thumb_x, "y": y + 0.03, "z": 0.0}
    for name, tip, pip, dx in (("index", 8, 6, -0.04), ("middle", 12, 10, 0.0), ("ring", 16, 14, 0.04), ("pinky", 20, 18, 0.08)):
        landmarks[pip] = {"x": x + dx, "y": y + 0.02, "z": 0.0}
        landmarks[tip] = {"x": x + dx, "y": y - 0.12 if fingers.get(name, False) else y + 0.08, "z": 0.0}
    return item


def test_transpose_note():
    assert transpose_note("C4", 2) == "D4"
    assert transpose_note("A3", -2) == "G3"


def test_swipe_changes_mode():
    engine = GestureEngine()
    engine.process([hand(x=0.20)], now=1.0)
    engine.process([hand(x=0.32)], now=1.15)
    result = engine.process([hand(x=0.50)], now=1.30)
    assert result["mode"] == "piano"
    assert any(event["type"] == "mode_changed" for event in result["events"])
    assert result["switchStatus"]["active"]
    assert "切换中" in result["switchStatus"]["text"]


def test_two_fists_exit_after_hold():
    engine = GestureEngine()
    engine.process([hand("Left", open_hand=False, index=0), hand("Right", open_hand=False, index=1)], now=1.0)
    result = engine.process([hand("Left", open_hand=False, index=0), hand("Right", open_hand=False, index=1)], now=3.1)
    assert any(event["type"] == "exit" for event in result["events"])


def test_volume_pinch_top_right():
    engine = GestureEngine()
    landmarks = make_landmarks(0.82, 0.18, open_hand=True)
    landmarks[4] = {"x": 0.82, "y": 0.16, "z": 0.0}
    landmarks[8] = {"x": 0.84, "y": 0.18, "z": 0.0}
    result = engine.process([{"label": "Right", "index": 0, "landmarks": landmarks}], now=1.0)
    volume_events = [event for event in result["events"] if event["type"] == "volume"]
    assert volume_events
    assert result["volume"] > 0.5


def test_drum_hit_requires_crossing_hit_line():
    engine = GestureEngine()
    engine.process([hand_with_index(index_x=0.18, index_y=0.20)], now=1.0)
    result = engine.process([hand_with_index(index_x=0.18, index_y=0.30)], now=1.18)
    triggers = [event for event in result["events"] if event["type"] == "music_trigger"]
    assert triggers
    assert triggers[0]["target"] == "snare"
    assert triggers[0]["method"] == "downstroke_line_cross"


def test_guitar_selects_root_and_quality_by_pointing():
    engine = GestureEngine()
    engine.set_mode("guitar")
    root_hand = hand_with_index("Left", index_x=0.34, index_y=0.56, index=0)
    quality_hand = hand_with_index("Right", index_x=0.88, index_y=0.48, index=1)
    engine.process([root_hand, quality_hand], now=1.0)
    result = engine.process([root_hand, quality_hand], now=1.25)
    assert result["guitar"]["root"] == "A"
    assert result["guitar"]["quality"] == "Maj"
    assert result["guitar"]["chord"] == "A"
    assert result["guitar"]["sustain"]
    result = engine.process([], now=1.40)
    assert not result["guitar"]["sustain"]


def test_guitar_stop_zone_disables_sustain():
    engine = GestureEngine()
    engine.set_mode("guitar")
    stop_hand = hand_with_index("Left", index_x=0.34, index_y=0.74, index=0)
    engine.process([stop_hand], now=1.0)
    result = engine.process([stop_hand], now=1.25)
    assert result["guitar"]["root"] == "Stop"
    assert result["guitar"]["chord"] == "Stop"
    assert not result["guitar"]["sustain"]


def point_for_piano_degree(degree, radius=0.16):
    center_x, center_y = 0.25, 0.52
    sector_size = 360 / 7
    angle = math.radians(270 + (degree - 1) * sector_size)
    return center_x + math.cos(angle) * radius, center_y + math.sin(angle) * radius


def test_piano_uses_left_wheel_and_right_octave_gesture():
    engine = GestureEngine()
    engine.set_mode("piano")
    x, y = point_for_piano_degree(3)
    left_3 = hand_with_index("Left", index_x=x, index_y=y, palm_x=0.24, palm_y=0.40, index=0)
    right_2 = hand_with_fingers("Right", x=0.75, fingers={"index": True, "middle": True}, index=1)
    result = engine.process([left_3, right_2], now=1.0)
    assert result["piano"]["activeNotes"] == ["E4"]
    assert result["piano"]["degree"] == 3
    assert result["piano"]["octaveChoice"] == 2
    assert result["piano"]["degreeLabel"] == "Mi"
    result = engine.process([left_3], now=1.10)
    assert result["piano"]["activeNotes"] == []


def test_piano_wheel_recognizes_all_degree_sectors():
    engine = GestureEngine()
    engine.set_mode("piano")
    right_1 = hand_with_fingers("Right", x=0.75, fingers={"index": True}, index=1)
    expected = {
        1: "C3",
        2: "D3",
        3: "E3",
        4: "F3",
        5: "G3",
        6: "A3",
        7: "B3",
    }
    for degree, note in expected.items():
        x, y = point_for_piano_degree(degree)
        left = hand_with_index("Left", index_x=x, index_y=y, palm_x=0.24, palm_y=0.52, index=0)
        result = engine.process([left, right_1], now=1.0 + degree * 0.01)
        assert result["piano"]["degree"] == degree
        assert result["piano"]["activeNotes"] == [note]


def test_piano_outside_wheel_is_silent():
    engine = GestureEngine()
    engine.set_mode("piano")
    gap_left = hand_with_index("Left", index_x=0.01, index_y=0.20, palm_x=0.24, palm_y=0.30, index=0)
    right_1 = hand_with_fingers("Right", x=0.75, fingers={"index": True}, index=1)
    result = engine.process([gap_left, right_1], now=1.0)
    assert result["piano"]["degree"] is None
    assert result["piano"]["activeNotes"] == []


def test_piano_octave_ignores_thumb_for_right_hand():
    engine = GestureEngine()
    engine.set_mode("piano")
    x, y = point_for_piano_degree(1)
    left_1 = hand_with_index("Left", index_x=x, index_y=y, palm_x=0.24, palm_y=0.30, index=0)
    thumb_noise_right = hand_with_fingers("Right", x=0.75, fingers={"thumb": True, "index": True, "middle": True}, index=1)
    result = engine.process([left_1, thumb_noise_right], now=1.0)
    assert result["piano"]["degree"] == 1
    assert result["piano"]["octaveChoice"] == 2
    assert result["piano"]["activeNotes"] == ["C4"]


def test_piano_octave_rejects_pinky_noise():
    engine = GestureEngine()
    engine.set_mode("piano")
    x, y = point_for_piano_degree(1)
    left_1 = hand_with_index("Left", index_x=x, index_y=y, palm_x=0.24, palm_y=0.30, index=0)
    pinky_noise_right = hand_with_fingers("Right", x=0.75, fingers={"index": True, "pinky": True}, index=1)
    result = engine.process([left_1, pinky_noise_right], now=1.0)
    assert result["piano"]["degree"] == 1
    assert result["piano"]["octaveChoice"] is None
    assert result["piano"]["activeNotes"] == []
