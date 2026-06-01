from __future__ import annotations

import math
import sys
import time
from typing import Iterable

import cv2
import numpy as np

from gesture_engine import (
    DRUM_ZONES,
    GUITAR_QUALITIES,
    GUITAR_QUALITY_WHEEL,
    GUITAR_ROOT_GESTURES,
    GUITAR_STRING_LINES,
    GUITAR_STRUM_RECT,
    MODE_TITLES,
    PIANO_ZONES,
    GestureEngine,
    note_to_midi,
)
from vision import HandTracker


class PygameAudio:
    def __init__(self) -> None:
        import pygame

        self.pygame = pygame
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.init()
        pygame.mixer.set_num_channels(24)
        self.sample_rate = 44100
        self.cache = {}
        self.volume = 0.75

    def set_volume(self, level: float) -> None:
        self.volume = max(0.0, min(1.0, level))

    def play_event(self, event: dict) -> None:
        instrument = event.get("instrument")
        intensity = float(event.get("intensity", 0.7))
        if instrument == "drums":
            self.play_drum(event["target"], intensity)
        elif instrument == "piano":
            for note in event.get("notes", []):
                self.play_note(note, 0.55, intensity, "piano")
        elif instrument == "guitar":
            self.play_chord(event.get("notes", []), intensity)

    def play_drum(self, name: str, intensity: float) -> None:
        key = ("drum", name)
        if key not in self.cache:
            if name == "kick":
                data = self._kick()
            elif name == "snare":
                data = self._noise(0.16, 0.72)
            else:
                data = self._noise(0.08, 1.0, high=True)
            self.cache[key] = self._sound(data)
        sound = self.cache[key]
        sound.set_volume(self.volume * intensity)
        sound.play()

    def play_note(self, note: str, duration: float, intensity: float, timbre: str) -> None:
        key = ("note", note, duration, timbre)
        if key not in self.cache:
            freq = 440.0 * (2 ** ((note_to_midi(note) - 69) / 12))
            data = self._tone(freq, duration, timbre)
            self.cache[key] = self._sound(data)
        sound = self.cache[key]
        sound.set_volume(self.volume * intensity)
        sound.play()

    def play_chord(self, notes: Iterable[str], intensity: float) -> None:
        for i, note in enumerate(notes):
            self.play_note(note, 0.75, intensity * (0.75 if i else 0.95), "guitar")

    def _sound(self, data: np.ndarray):
        samples = np.int16(np.clip(data, -1, 1) * 32767)
        return self.pygame.sndarray.make_sound(samples)

    def _tone(self, freq: float, duration: float, timbre: str) -> np.ndarray:
        t = np.linspace(0, duration, int(self.sample_rate * duration), False)
        if timbre == "guitar":
            wave = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t)
            envelope = np.exp(-4.6 * t)
        else:
            wave = np.sin(2 * np.pi * freq * t) + 0.18 * np.sin(2 * np.pi * freq * 2 * t)
            attack = np.minimum(t / 0.025, 1.0)
            envelope = attack * np.exp(-2.8 * t)
        return (wave * envelope * 0.42).astype(np.float32)

    def _kick(self) -> np.ndarray:
        duration = 0.26
        t = np.linspace(0, duration, int(self.sample_rate * duration), False)
        freq = 95 * np.exp(-10 * t) + 42
        phase = 2 * np.pi * np.cumsum(freq) / self.sample_rate
        return (np.sin(phase) * np.exp(-8 * t) * 0.95).astype(np.float32)

    def _noise(self, duration: float, decay: float, high: bool = False) -> np.ndarray:
        t = np.linspace(0, duration, int(self.sample_rate * duration), False)
        noise = np.random.uniform(-1, 1, len(t))
        if high:
            noise = np.concatenate([[0], np.diff(noise)])
        return (noise * np.exp(-decay * 25 * t) * 0.6).astype(np.float32)


def draw_overlay(frame, state: dict, flashes: list[tuple[float, str, str]]) -> None:
    height, width = frame.shape[:2]
    mode = state["mode"]
    now = time.time()

    if mode == "drums":
        for zone in DRUM_ZONES:
            active = any(kind == "drums" and target == zone["id"] and now - ts < 0.18 for ts, kind, target in flashes)
            draw_zone(frame, zone["rect"], zone["name"], zone["color"], active)
            hit_y = int(zone["hit_y"] * height)
            rx, _, rw, _ = zone["rect"]
            cv2.line(frame, (int(rx * width), hit_y), (int((rx + rw) * width), hit_y), (255, 255, 255), 3)
    elif mode == "piano":
        for key in PIANO_ZONES:
            active = any(kind == "piano" and target == key["note"] and now - ts < 0.16 for ts, kind, target in flashes)
            draw_zone(frame, key["rect"], key["note"], key["color"], active, text_dark=True)
    elif mode == "guitar":
        guitar = state.get("guitar", {})
        root = guitar.get("root", "C")
        quality = guitar.get("quality", "Maj")
        for item in GUITAR_ROOT_GESTURES:
            active = item["root"] == root
            draw_zone(frame, item["rect"], item["root"], (66, 83, 98) if active else (28, 35, 38), active)

        wheel = GUITAR_QUALITY_WHEEL
        cx, cy = int(width * wheel["center"][0]), int(height * wheel["center"][1])
        radius = int(min(width, height) * wheel["radius"])
        cv2.circle(frame, (cx, cy), radius, (230, 235, 240), 2)
        cv2.circle(frame, (cx, cy), int(radius * 0.38), (18, 22, 30), -1)
        for i, item in enumerate(GUITAR_QUALITIES):
            angle = math.radians(i * 60)
            tx = int(cx + math.cos(angle) * radius * 0.70)
            ty = int(cy + math.sin(angle) * radius * 0.70)
            color = (255, 255, 255) if item["id"] == quality else (190, 198, 206)
            cv2.putText(frame, item["label"], (tx - 24, ty + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.58, color, 2)

        rx, ry, rw, rh = GUITAR_STRUM_RECT
        cv2.rectangle(frame, (int(width * rx), int(height * ry)), (int(width * (rx + rw)), int(height * (ry + rh))), (98, 190, 255), 3)
        for line_y in GUITAR_STRING_LINES:
            y = int(height * line_y)
            cv2.line(frame, (int(width * rx), y), (int(width * (rx + rw)), y), (205, 225, 235), 2)
        cv2.putText(frame, f"Chord {guitar.get('chord', 'C')}", (32, height - 46), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

    cv2.rectangle(frame, (0, 0), (width, 72), (18, 22, 30), -1)
    status = state.get("switchStatus", {})
    title = status.get("text") if status.get("text") else MODE_TITLES[mode]
    cv2.putText(frame, f"{title}  Volume {int(state['volume'] * 100)}%", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (244, 246, 250), 2)
    cv2.putText(frame, "Swipe open palm: switch mode | Two fists 2s or Q: exit | Pinch top-right: volume", (20, height - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (235, 240, 245), 2)

    for hand in state["hands"]:
        cv2.putText(frame, f"{hand['label']} {hand['fingerCount']} fingers", (int(hand["palm"]["x"] * width), int(hand["palm"]["y"] * height)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (80, 245, 180), 2)


def draw_zone(frame, rect, label: str, color, active: bool, text_dark: bool = False) -> None:
    height, width = frame.shape[:2]
    x, y, w, h = rect
    x1, y1 = int(x * width), int(y * height)
    x2, y2 = int((x + w) * width), int((y + h) * height)
    fill = tuple(min(255, int(c * (1.45 if active else 0.65))) for c in color)
    cv2.rectangle(frame, (x1, y1), (x2, y2), fill, -1)
    cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), 3 if active else 2)
    if active:
        cv2.circle(frame, ((x1 + x2) // 2, (y1 + y2) // 2), int(min(x2 - x1, y2 - y1) * 0.38), (255, 255, 255), 3)
    text_color = (25, 25, 28) if text_dark else (255, 255, 255)
    cv2.putText(frame, label, (x1 + 8, y1 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.68, text_color, 2)


def main() -> int:
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Cannot open camera. Check camera permission or change cv2.VideoCapture(0).")
        return 1

    try:
        audio = PygameAudio()
    except Exception as exc:
        print(f"Audio initialization failed: {exc}")
        return 1

    try:
        tracker = HandTracker(max_num_hands=2)
    except Exception as exc:
        print(f"Hand tracker initialization failed: {exc}")
        cap.release()
        return 1
    engine = GestureEngine()
    flashes: list[tuple[float, str, str]] = []
    print("Standalone gesture instrument started. Press Q or hold two fists for 2 seconds to exit.")

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                continue

            hands, display = tracker.detect(frame)
            state = engine.process(hands)
            audio.set_volume(state["volume"])
            for event in state["events"]:
                if event["type"] == "music_trigger":
                    audio.play_event(event)
                    flashes.append((time.time(), event["instrument"], event["target"]))
                elif event["type"] == "exit":
                    print("Exit gesture detected.")
                    return 0

            flashes = [item for item in flashes if time.time() - item[0] < 0.35]
            draw_overlay(display, state, flashes)
            cv2.imshow("Gesture Instrument - Standalone", display)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                return 0
    finally:
        tracker.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    sys.exit(main())
