from __future__ import annotations

import time
from typing import Any
from pathlib import Path
from urllib.request import urlretrieve

import cv2
import mediapipe as mp


HAND_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
HAND_CONNECTIONS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (0, 17),
)


class HandTracker:
    def __init__(self, max_num_hands: int = 2) -> None:
        self.backend = "legacy" if hasattr(mp, "solutions") else "tasks"
        self.hands = None
        self.landmarker = None
        if self.backend == "legacy":
            self.mp_hands = mp.solutions.hands
            self.mp_draw = mp.solutions.drawing_utils
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=max_num_hands,
                model_complexity=1,
                min_detection_confidence=0.65,
                min_tracking_confidence=0.55,
            )
        else:
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision

            model_path = ensure_hand_model()
            options = vision.HandLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_path=str(model_path)),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=max_num_hands,
                min_hand_detection_confidence=0.65,
                min_hand_presence_confidence=0.55,
                min_tracking_confidence=0.55,
            )
            self.landmarker = vision.HandLandmarker.create_from_options(options)
        self.last_time = time.time()
        self.last_timestamp_ms = 0
        self.fps = 0.0

    def detect(self, frame_bgr) -> tuple[list[dict[str, Any]], Any]:
        frame_bgr = cv2.flip(frame_bgr, 1)
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        if self.backend == "legacy":
            hands = self._detect_legacy(rgb, frame_bgr)
        else:
            hands = self._detect_tasks(rgb, frame_bgr)

        now = time.time()
        dt = max(0.001, now - self.last_time)
        self.fps = 0.90 * self.fps + 0.10 * (1.0 / dt) if self.fps else 1.0 / dt
        self.last_time = now
        return hands, frame_bgr

    def _detect_legacy(self, rgb, frame_bgr) -> list[dict[str, Any]]:
        result = self.hands.process(rgb)
        hands: list[dict[str, Any]] = []

        if result.multi_hand_landmarks:
            handedness = result.multi_handedness or []
            for index, hand_landmarks in enumerate(result.multi_hand_landmarks):
                label = "Unknown"
                score = 0.0
                if index < len(handedness):
                    item = handedness[index].classification[0]
                    label = item.label
                    score = item.score
                landmarks = [
                    {"x": lm.x, "y": lm.y, "z": lm.z}
                    for lm in hand_landmarks.landmark
                ]
                hands.append(
                    {
                        "index": index,
                        "label": label,
                        "score": score,
                        "landmarks": landmarks,
                        "raw": hand_landmarks,
                    }
                )
                self.mp_draw.draw_landmarks(
                    frame_bgr,
                    hand_landmarks,
                    self.mp_hands.HAND_CONNECTIONS,
                )
        return hands

    def _detect_tasks(self, rgb, frame_bgr) -> list[dict[str, Any]]:
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp_ms = max(int(time.time() * 1000), self.last_timestamp_ms + 1)
        self.last_timestamp_ms = timestamp_ms
        result = self.landmarker.detect_for_video(image, timestamp_ms)
        hands: list[dict[str, Any]] = []

        for index, hand_landmarks in enumerate(result.hand_landmarks or []):
            label = "Unknown"
            score = 0.0
            if result.handedness and index < len(result.handedness) and result.handedness[index]:
                category = result.handedness[index][0]
                label = category.category_name
                score = category.score
            landmarks = [
                {"x": lm.x, "y": lm.y, "z": lm.z}
                for lm in hand_landmarks
            ]
            hands.append(
                {
                    "index": index,
                    "label": label,
                    "score": score,
                    "landmarks": landmarks,
                }
            )
            draw_landmarks(frame_bgr, landmarks)
        return hands

    def close(self) -> None:
        if self.hands is not None:
            self.hands.close()
        if self.landmarker is not None:
            self.landmarker.close()


def ensure_hand_model() -> Path:
    model_dir = Path.home() / ".gesture_instrument_models"
    model_dir.mkdir(exist_ok=True)
    model_path = model_dir / "hand_landmarker.task"
    if not model_path.exists():
        print("Downloading MediaPipe hand landmarker model...")
        urlretrieve(HAND_MODEL_URL, model_path)
    return model_path


def draw_landmarks(frame_bgr, landmarks: list[dict[str, float]]) -> None:
    height, width = frame_bgr.shape[:2]
    points = [(int(item["x"] * width), int(item["y"] * height)) for item in landmarks]
    for start, end in HAND_CONNECTIONS:
        cv2.line(frame_bgr, points[start], points[end], (105, 235, 170), 2)
    for point in points:
        cv2.circle(frame_bgr, point, 4, (255, 255, 255), -1)
