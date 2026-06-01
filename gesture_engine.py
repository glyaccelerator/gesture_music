from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
import math
import time
from typing import Any


MODES = ("drums", "piano", "guitar")
MODE_TITLES = {
    "drums": "Drums",
    "piano": "Piano",
    "guitar": "Guitar",
}

DRUM_ZONES = [
    {"id": "snare", "name": "Snare", "rect": (0.07, 0.14, 0.24, 0.23), "hit_y": 0.255, "color": (18, 98, 255)},
    {"id": "kick", "name": "Kick", "rect": (0.07, 0.42, 0.26, 0.28), "hit_y": 0.56, "color": (255, 58, 25)},
    {"id": "hihat", "name": "Hi-Hat", "rect": (0.69, 0.26, 0.25, 0.25), "hit_y": 0.385, "color": (106, 220, 196)},
]

PIANO_ROWS = [
    ("High C", ("C5", "D5", "E5", "F5", "G5", "A5", "B5"), (92, 185, 255), 0.18),
    ("Middle C", ("C4", "D4", "E4", "F4", "G4", "A4", "B4"), (112, 214, 154), 0.72),
]

SIMPLE_NOTE_LABELS = {
    "C": "1",
    "D": "2",
    "E": "3",
    "F": "4",
    "G": "5",
    "A": "6",
    "B": "7",
}

PIANO_NOTES = [note for _, notes, _, _ in PIANO_ROWS for note in notes]

PIANO_DEGREE_NOTES = {
    1: "C",
    2: "D",
    3: "E",
    4: "F",
    5: "G",
    6: "A",
    7: "B",
}
PIANO_OCTAVE_CHOICES = {
    1: {"octave": 3, "label": "低八度"},
    2: {"octave": 4, "label": "中央C"},
    3: {"octave": 5, "label": "高八度"},
}
PIANO_SOLFEGE = {
    1: "Do",
    2: "Re",
    3: "Mi",
    4: "Fa",
    5: "So",
    6: "La",
    7: "Si",
}
PIANO_DEGREE_WHEEL = {
    "center": (0.25, 0.52),
    "radius": 0.24,
    "sectors": [{"degree": degree, "label": PIANO_SOLFEGE[degree]} for degree in range(1, 8)],
}

GUITAR_ROOT_GESTURES = [
    {"root": "C", "number": "1", "name": "C", "rect": (0.05, 0.12, 0.18, 0.15)},
    {"root": "D", "number": "2", "name": "D", "rect": (0.25, 0.12, 0.18, 0.15)},
    {"root": "E", "number": "3", "name": "E", "rect": (0.05, 0.30, 0.18, 0.15)},
    {"root": "F", "number": "4", "name": "F", "rect": (0.25, 0.30, 0.18, 0.15)},
    {"root": "G", "number": "5", "name": "G", "rect": (0.05, 0.48, 0.18, 0.15)},
    {"root": "A", "number": "6", "name": "A", "rect": (0.25, 0.48, 0.18, 0.15)},
    {"root": "B", "number": "7", "name": "B", "rect": (0.05, 0.66, 0.18, 0.15)},
    {"root": "Stop", "number": "0", "name": "Stop", "rect": (0.25, 0.66, 0.18, 0.15)},
]

GUITAR_QUALITIES = [
    {"id": "Maj", "label": "Maj", "intervals": (0, 4, 7), "color": (65, 116, 205)},
    {"id": "7", "label": "7", "intervals": (0, 4, 7, 10), "color": (186, 168, 55)},
    {"id": "Min7", "label": "Min7", "intervals": (0, 3, 7, 10), "color": (130, 76, 132)},
    {"id": "Maj7", "label": "Maj7", "intervals": (0, 4, 7, 11), "color": (78, 170, 142)},
    {"id": "add9", "label": "add9", "intervals": (0, 4, 7, 14), "color": (226, 86, 111)},
    {"id": "dim7", "label": "dim7", "intervals": (0, 3, 6, 9), "color": (42, 122, 102)},
]

GUITAR_QUALITY_WHEEL = {"center": (0.74, 0.48), "radius": 0.20}
GUITAR_STRUM_RECT = (0.45, 0.40, 0.22, 0.30)
GUITAR_STRING_LINES = (0.43, 0.485, 0.54, 0.595, 0.65, 0.705)

FINGER_TIPS = {
    "thumb": 4,
    "index": 8,
    "middle": 12,
    "ring": 16,
    "pinky": 20,
}
FINGER_PIPS = {
    "index": 6,
    "middle": 10,
    "ring": 14,
    "pinky": 18,
}


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def point_in_rect(point: tuple[float, float], rect: tuple[float, float, float, float]) -> bool:
    x, y = point
    rx, ry, rw, rh = rect
    return rx <= x <= rx + rw and ry <= y <= ry + rh


def distance(a: dict[str, float], b: dict[str, float]) -> float:
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def inner_rect(rect: tuple[float, float, float, float], x_margin: float, y_margin: float) -> tuple[float, float, float, float]:
    x, y, width, height = rect
    dx = width * x_margin
    dy = height * y_margin
    return (x + dx, y + dy, width - 2 * dx, height - 2 * dy)


def piano_rects() -> list[dict[str, Any]]:
    left, width = 0.05, 0.90
    key_width = width / 7
    key_height = 0.18
    rects = []
    for octave_name, notes, color, row_top in PIANO_ROWS:
        for i, note in enumerate(notes):
            simple = SIMPLE_NOTE_LABELS[note[0]]
            rects.append(
                {
                    "id": note,
                    "note": note,
                    "rect": (left + i * key_width, row_top, key_width, key_height),
                    "row": octave_name,
                    "color": color,
                    "simple": simple,
                    "black": False,
                }
            )
    return rects


PIANO_ZONES = piano_rects()


@dataclass
class HandInfo:
    id: str
    label: str
    landmarks: list[dict[str, float]]
    finger_states: dict[str, bool]
    finger_count: int
    palm: tuple[float, float]
    pinch_distance: float

    @property
    def is_open(self) -> bool:
        return self.finger_count >= 4

    @property
    def is_fist(self) -> bool:
        return self.finger_count <= 1


@dataclass
class GestureEngine:
    mode: str = "drums"
    volume: float = 0.75
    mode_index: int = 0
    last_mode_switch: float = 0.0
    last_triggers: dict[str, float] = field(default_factory=lambda: defaultdict(float))
    previous_tips: dict[str, dict[str, tuple[float, float, float]]] = field(default_factory=dict)
    swipe_history: dict[str, deque[tuple[float, float]]] = field(default_factory=lambda: defaultdict(lambda: deque(maxlen=12)))
    fist_started_at: float | None = None
    volume_locked: bool = False
    last_guitar_strum: float = 0.0
    current_chord: str = "C"
    current_guitar_root: str = "C"
    current_guitar_quality: str = "Maj"
    current_guitar_active: bool = False
    current_transpose: int = 0
    active_piano_notes: list[str] = field(default_factory=list)
    current_piano_degree: int | None = None
    current_piano_octave_choice: int | None = None
    piano_degree_candidate: int | None = None
    piano_degree_candidate_since: float = 0.0
    piano_octave_candidate: int | None = None
    piano_octave_candidate_since: float = 0.0
    root_candidate: str | None = None
    root_candidate_since: float = 0.0
    quality_candidate: str | None = None
    quality_candidate_since: float = 0.0
    switch_until: float = 0.0
    switch_text: str = ""
    gesture_status_text: str = ""

    def set_mode(self, mode: str) -> None:
        if mode in MODES:
            self.mode = mode
            self.mode_index = MODES.index(mode)

    def set_volume(self, level: float) -> None:
        self.volume = clamp(level, 0.0, 1.0)

    def process(self, hands: list[dict[str, Any]], now: float | None = None) -> dict[str, Any]:
        now = now if now is not None else time.time()
        infos = [self._hand_info(hand) for hand in hands if len(hand.get("landmarks", [])) >= 21]
        events: list[dict[str, Any]] = []
        self.gesture_status_text = ""
        self.active_piano_notes = []
        self.current_guitar_active = False

        mode_event = self._detect_swipe_mode(infos, now)
        if mode_event:
            events.append(mode_event)

        volume_event = self._detect_volume_gesture(infos)
        if volume_event:
            events.append(volume_event)

        if self._detect_exit_gesture(infos, now):
            events.append({"type": "exit", "holdSeconds": 2.0})

        if self.mode == "drums":
            events.extend(self._detect_drum_hits(infos, now))
        elif self.mode == "piano":
            events.extend(self._detect_piano_hits(infos, now))
        elif self.mode == "guitar":
            events.extend(self._detect_guitar(infos, now))

        self._store_previous_tips(infos, now)
        return {
            "mode": self.mode,
            "modeTitle": MODE_TITLES[self.mode],
            "volume": round(self.volume, 3),
            "hands": [self._public_hand(info) for info in infos],
            "events": events,
            "zones": {
                "drums": DRUM_ZONES,
                "piano": PIANO_ZONES,
            },
            "guitar": {
                "chord": self.current_chord,
                "root": self.current_guitar_root,
                "quality": self.current_guitar_quality,
                "transpose": self.current_transpose,
                "strumRect": GUITAR_STRUM_RECT,
                "stringLines": GUITAR_STRING_LINES,
                "rootGestures": GUITAR_ROOT_GESTURES,
                "qualities": GUITAR_QUALITIES,
                "qualityWheel": GUITAR_QUALITY_WHEEL,
                "notes": [] if self.current_guitar_root == "Stop" else guitar_chord_notes(self.current_guitar_root, self.current_guitar_quality),
                "sustain": self.mode == "guitar" and self.current_guitar_active,
            },
            "piano": {
                "activeNotes": self.active_piano_notes,
                "degree": self.current_piano_degree,
                "degreeLabel": PIANO_SOLFEGE.get(self.current_piano_degree),
                "octaveChoice": self.current_piano_octave_choice,
                "octaveLabel": PIANO_OCTAVE_CHOICES.get(self.current_piano_octave_choice, {}).get("label"),
                "activeLabel": self._active_piano_label(),
                "degreeWheel": {
                    **PIANO_DEGREE_WHEEL,
                    "selectedDegree": self.current_piano_degree,
                },
            },
            "switchStatus": {
                "active": now < self.switch_until,
                "text": self.switch_text if now < self.switch_until else self.gesture_status_text,
                "remaining": round(max(0.0, self.switch_until - now), 1),
            },
        }

    def _hand_info(self, hand: dict[str, Any]) -> HandInfo:
        label = hand.get("label", "Unknown")
        index = hand.get("index", 0)
        landmarks = hand["landmarks"]
        finger_states = self._finger_states(landmarks, label)
        palm = self._palm_center(landmarks)
        return HandInfo(
            id=f"{label}-{index}",
            label=label,
            landmarks=landmarks,
            finger_states=finger_states,
            finger_count=sum(1 for value in finger_states.values() if value),
            palm=palm,
            pinch_distance=distance(landmarks[4], landmarks[8]),
        )

    def _finger_states(self, landmarks: list[dict[str, float]], label: str) -> dict[str, bool]:
        states: dict[str, bool] = {}
        for finger, tip_id in FINGER_TIPS.items():
            if finger == "thumb":
                thumb_tip = landmarks[4]
                thumb_ip = landmarks[3]
                if label == "Left":
                    states[finger] = thumb_tip["x"] > thumb_ip["x"] + 0.025
                else:
                    states[finger] = thumb_tip["x"] < thumb_ip["x"] - 0.025
                continue
            states[finger] = landmarks[tip_id]["y"] < landmarks[FINGER_PIPS[finger]]["y"] - 0.018
        return states

    def _palm_center(self, landmarks: list[dict[str, float]]) -> tuple[float, float]:
        ids = (0, 5, 9, 13, 17)
        return (
            sum(landmarks[i]["x"] for i in ids) / len(ids),
            sum(landmarks[i]["y"] for i in ids) / len(ids),
        )

    def _detect_swipe_mode(self, hands: list[HandInfo], now: float) -> dict[str, Any] | None:
        if now - self.last_mode_switch < 0.9:
            return None
        for hand in hands:
            if not hand.is_open:
                self.swipe_history[hand.id].clear()
                continue
            history = self.swipe_history[hand.id]
            history.append((now, hand.palm[0]))
            if len(history) < 3:
                continue
            start_t, start_x = history[0]
            dt = now - start_t
            dx = hand.palm[0] - start_x
            if abs(dx) >= 0.10:
                direction_text = "右滑中" if dx > 0 else "左滑中"
                self.gesture_status_text = f"{direction_text}：{MODE_TITLES[self.mode]}"
            if 0.12 <= dt <= 0.85 and abs(dx) >= 0.25:
                direction = "right" if dx > 0 else "left"
                self.mode_index = (self.mode_index + (1 if direction == "right" else -1)) % len(MODES)
                self.mode = MODES[self.mode_index]
                self.last_mode_switch = now
                self.switch_until = now + 3.0
                self.switch_text = f"切换中：{MODE_TITLES[self.mode]}"
                history.clear()
                return {
                    "type": "mode_changed",
                    "mode": self.mode,
                    "modeTitle": MODE_TITLES[self.mode],
                    "direction": direction,
                    "switchingSeconds": 3.0,
                    "text": self.switch_text,
                }
        return None

    def _detect_volume_gesture(self, hands: list[HandInfo]) -> dict[str, Any] | None:
        active = None
        for hand in hands:
            thumb = hand.landmarks[4]
            index = hand.landmarks[8]
            pinch_center = ((thumb["x"] + index["x"]) / 2, (thumb["y"] + index["y"]) / 2)
            if hand.pinch_distance < 0.055 and pinch_center[0] > 0.72 and pinch_center[1] < 0.40:
                active = pinch_center
                break
        if active is None:
            self.volume_locked = False
            return None
        self.volume_locked = True
        self.set_volume(1.0 - clamp((active[1] - 0.08) / 0.30, 0.0, 1.0))
        return {"type": "volume", "level": round(self.volume, 3)}

    def _detect_exit_gesture(self, hands: list[HandInfo], now: float) -> bool:
        fist_count = sum(1 for hand in hands if hand.is_fist)
        if fist_count >= 2:
            if self.fist_started_at is None:
                self.fist_started_at = now
            return now - self.fist_started_at >= 2.0
        self.fist_started_at = None
        return False

    def _detect_drum_hits(self, hands: list[HandInfo], now: float) -> list[dict[str, Any]]:
        events = []
        for hand in hands:
            for finger in ("index", "middle"):
                tip = hand.landmarks[FINGER_TIPS[finger]]
                point = (tip["x"], tip["y"])
                previous = self.previous_tips.get(hand.id, {}).get(finger)
                if not previous:
                    continue
                velocity_x, velocity_y = self._finger_velocity(previous, point, now)
                if velocity_y < 0.24:
                    continue
                for zone in DRUM_ZONES:
                    if self._crossed_drum_hit_line(previous, point, zone) and self._cooldown_ready(f"drum:{zone['id']}:{hand.id}:{finger}", now, 0.16):
                        events.append(
                            {
                                "type": "music_trigger",
                                "instrument": "drums",
                                "target": zone["id"],
                                "name": zone["name"],
                                "method": "downstroke_line_cross",
                                "intensity": clamp((velocity_y + abs(velocity_x) * 0.2) / 1.0, 0.35, 1.0),
                            }
                        )
        return events

    def _detect_piano_hits(self, hands: list[HandInfo], now: float) -> list[dict[str, Any]]:
        degree_candidate = None
        octave_candidate = None
        for hand in hands:
            index_tip = hand.landmarks[FINGER_TIPS["index"]]
            if index_tip["x"] < 0.50:
                degree_candidate = self._piano_degree_from_point(index_tip)
            else:
                digit = self._octave_digit(hand)
                if digit is not None:
                    octave_candidate = digit

        self.current_piano_degree = degree_candidate
        self.current_piano_octave_choice = octave_candidate

        if self.current_piano_degree and self.current_piano_octave_choice:
            note_name = PIANO_DEGREE_NOTES[self.current_piano_degree]
            octave = PIANO_OCTAVE_CHOICES[self.current_piano_octave_choice]["octave"]
            self.active_piano_notes = [f"{note_name}{octave}"]
        return []

    def _piano_degree_from_point(self, point: dict[str, float]) -> int | None:
        cx, cy = PIANO_DEGREE_WHEEL["center"]
        radius = PIANO_DEGREE_WHEEL["radius"]
        dx = point["x"] - cx
        dy = point["y"] - cy
        if math.hypot(dx, dy) > radius:
            return None
        angle = (math.degrees(math.atan2(dy, dx)) + 360) % 360
        sector_size = 360 / 7
        normalized = (angle - (270 - sector_size / 2) + 360) % 360
        return int(normalized // sector_size) + 1

    def _octave_digit(self, hand: HandInfo) -> int | None:
        fingers = hand.finger_states
        index = fingers.get("index", False)
        middle = fingers.get("middle", False)
        ring = fingers.get("ring", False)
        pinky = fingers.get("pinky", False)
        if pinky or not index:
            return None
        if not middle and not ring:
            return 1
        if middle and not ring:
            return 2
        if middle and ring:
            return 3
        return None

    def _active_piano_label(self) -> str:
        if not (self.active_piano_notes and self.current_piano_degree and self.current_piano_octave_choice):
            return ""
        degree = PIANO_SOLFEGE[self.current_piano_degree]
        octave = PIANO_OCTAVE_CHOICES[self.current_piano_octave_choice]["label"]
        return f"{degree} / {self.active_piano_notes[0]} / {octave}"

    def _gesture_digit(self, hand: HandInfo, max_digit: int = 7) -> int | None:
        fingers = hand.finger_states
        thumb = fingers.get("thumb", False)
        index = fingers.get("index", False)
        middle = fingers.get("middle", False)
        ring = fingers.get("ring", False)
        pinky = fingers.get("pinky", False)
        pattern = (thumb, index, middle, ring, pinky)

        if pattern == (False, True, False, False, False):
            return 1
        if pattern == (False, True, True, False, False):
            return 2
        if max_digit <= 3 and pattern == (True, True, True, False, False):
            return 3
        if pattern == (False, True, True, True, False):
            return 3
        if pattern == (False, True, True, True, True) and max_digit >= 4:
            return 4
        if pattern == (True, True, True, True, True) and max_digit >= 5:
            return 5
        if pattern == (True, False, False, False, True) and max_digit >= 6:
            return 6
        if pattern == (True, True, True, False, False) and max_digit >= 7:
            return 7
        return None

    def _detect_guitar(self, hands: list[HandInfo], now: float) -> list[dict[str, Any]]:
        events = []
        root_candidate = None
        quality_candidate = None
        for hand in hands:
            point = hand.landmarks[8]
            root = self._root_from_point(point)
            if root:
                root_candidate = root
            quality = self._quality_from_point(point)
            if quality:
                quality_candidate = quality

        if root_candidate and self._stable_selection("root", root_candidate, now):
            self.current_guitar_root = root_candidate
            self.current_guitar_active = root_candidate != "Stop"

        if quality_candidate and self._stable_selection("quality", quality_candidate, now):
            self.current_guitar_quality = quality_candidate

        if root_candidate is None:
            self.current_guitar_active = False

        if self.current_guitar_root == "Stop":
            self.current_chord = "Stop"
            self.current_guitar_active = False
            return events

        notes = guitar_chord_notes(self.current_guitar_root, self.current_guitar_quality)
        self.current_chord = f"{self.current_guitar_root}{'' if self.current_guitar_quality == 'Maj' else self.current_guitar_quality}"
        return events

    def _root_from_point(self, point: dict[str, float]) -> str | None:
        xy = (point["x"], point["y"])
        for item in GUITAR_ROOT_GESTURES:
            if point_in_rect(xy, item["rect"]):
                return item["root"]
        return None

    def _stable_selection(self, kind: str, value: str, now: float) -> bool:
        candidate_attr = f"{kind}_candidate"
        since_attr = f"{kind}_candidate_since"
        if getattr(self, candidate_attr) != value:
            setattr(self, candidate_attr, value)
            setattr(self, since_attr, now)
            return False
        return now - getattr(self, since_attr) >= 0.18

    def _quality_from_point(self, point: dict[str, float]) -> str | None:
        cx, cy = GUITAR_QUALITY_WHEEL["center"]
        radius = GUITAR_QUALITY_WHEEL["radius"]
        dx = point["x"] - cx
        dy = point["y"] - cy
        if math.hypot(dx, dy) > radius * 1.15:
            return None
        angle = (math.degrees(math.atan2(dy, dx)) + 360) % 360
        sector = int(((angle + 30) % 360) // 60)
        return GUITAR_QUALITIES[sector]["id"]

    def _choose_hand(self, hands: list[HandInfo], label: str) -> HandInfo | None:
        for hand in hands:
            if hand.label == label:
                return hand
        return None

    def _finger_down_speed(self, hand_id: str, finger: str, point: tuple[float, float], now: float) -> float:
        previous = self.previous_tips.get(hand_id, {}).get(finger)
        if not previous:
            return 0.0
        return self._finger_velocity(previous, point, now)[1]

    def _finger_velocity(self, previous: tuple[float, float, float], point: tuple[float, float], now: float) -> tuple[float, float]:
        dt = max(0.001, now - previous[2])
        return ((point[0] - previous[0]) / dt, (point[1] - previous[1]) / dt)

    def _crossed_drum_hit_line(self, previous: tuple[float, float, float], point: tuple[float, float], zone: dict[str, Any]) -> bool:
        x, y = point
        prev_y = previous[1]
        rx, ry, rw, rh = zone["rect"]
        hit_y = zone["hit_y"]
        horizontal_margin = rw * 0.12
        vertical_room = ry <= y <= ry + rh + 0.04
        crossed_down = prev_y < hit_y <= y
        inside_x = rx - horizontal_margin <= x <= rx + rw + horizontal_margin
        return crossed_down and inside_x and vertical_room

    def _crossed_guitar_strings(self, previous: tuple[float, float, float], point: tuple[float, float]) -> int:
        x, y = point
        prev_y = previous[1]
        rx, ry, rw, rh = GUITAR_STRUM_RECT
        if not (rx <= x <= rx + rw and ry - 0.04 <= y <= ry + rh + 0.04):
            return 0
        low = min(prev_y, y)
        high = max(prev_y, y)
        return sum(1 for line_y in GUITAR_STRING_LINES if low < line_y <= high)

    def _cooldown_ready(self, key: str, now: float, seconds: float) -> bool:
        if now - self.last_triggers[key] < seconds:
            return False
        self.last_triggers[key] = now
        return True

    def _store_previous_tips(self, hands: list[HandInfo], now: float) -> None:
        active_ids = set()
        for hand in hands:
            active_ids.add(hand.id)
            self.previous_tips.setdefault(hand.id, {})
            for finger, tip_id in FINGER_TIPS.items():
                tip = hand.landmarks[tip_id]
                self.previous_tips[hand.id][finger] = (tip["x"], tip["y"], now)
        for hand_id in list(self.previous_tips):
            if hand_id not in active_ids:
                self.previous_tips.pop(hand_id, None)

    def _public_hand(self, info: HandInfo) -> dict[str, Any]:
        return {
            "id": info.id,
            "label": info.label,
            "fingerCount": info.finger_count,
            "fingers": info.finger_states,
            "palm": {"x": round(info.palm[0], 3), "y": round(info.palm[1], 3)},
            "pinch": round(info.pinch_distance, 3),
        }


NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def note_to_midi(note: str) -> int:
    if len(note) < 2:
        raise ValueError(f"Invalid note: {note}")
    if note[1] == "#":
        name = note[:2]
        octave = int(note[2:])
    else:
        name = note[0]
        octave = int(note[1:])
    return (octave + 1) * 12 + NOTE_NAMES.index(name)


def midi_to_note(midi: int) -> str:
    octave = midi // 12 - 1
    return f"{NOTE_NAMES[midi % 12]}{octave}"


def transpose_note(note: str, semitones: int) -> str:
    return midi_to_note(note_to_midi(note) + semitones)


def guitar_chord_notes(root: str, quality: str) -> list[str]:
    quality_info = next((item for item in GUITAR_QUALITIES if item["id"] == quality), GUITAR_QUALITIES[0])
    root_midi = note_to_midi(f"{root}3")
    return [midi_to_note(root_midi + interval) for interval in quality_info["intervals"]]
