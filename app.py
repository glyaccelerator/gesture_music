from __future__ import annotations

import math
import threading
import time
from typing import Any

import cv2
from flask import Flask, Response, jsonify, render_template
from flask_socketio import SocketIO, emit

from gesture_engine import (
    DRUM_ZONES,
    GUITAR_QUALITIES,
    GUITAR_QUALITY_WHEEL,
    GUITAR_ROOT_GESTURES,
    GUITAR_STRING_LINES,
    GUITAR_STRUM_RECT,
    MODE_TITLES,
    GestureEngine,
)
from vision import HandTracker


app = Flask(__name__)
app.config["SECRET_KEY"] = "gesture-band-demo"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

engine = GestureEngine()
state_lock = threading.Lock()
latest_frame: bytes | None = None
latest_state: dict[str, Any] = {
    "mode": engine.mode,
    "modeTitle": MODE_TITLES[engine.mode],
    "volume": engine.volume,
    "hands": [],
    "events": [],
    "cameraReady": False,
    "fps": 0,
}
events_buffer: list[dict[str, Any]] = []
worker_started = False


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/client")
def client_index():
    return render_template("client.html")


@app.route("/favicon.ico")
def favicon():
    return app.send_static_file("favicon.svg")


@app.route("/health")
def health():
    return jsonify({"ok": True, "mode": engine.mode})


@app.route("/api/state")
def api_state():
    with state_lock:
        return jsonify(latest_state)


@app.route("/api/events")
def api_events():
    with state_lock:
        events = list(events_buffer)
        events_buffer.clear()
    return jsonify({"events": events})


@app.route("/video_feed")
def video_feed():
    def stream():
        while True:
            with state_lock:
                frame = latest_frame
            if frame:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
            time.sleep(0.035)

    return Response(stream(), mimetype="multipart/x-mixed-replace; boundary=frame")


@socketio.on("connect")
def on_connect():
    ensure_worker()
    with state_lock:
        emit("vision_state", latest_state)


@socketio.on("ui_volume")
def on_ui_volume(data):
    level = float(data.get("level", engine.volume))
    engine.set_volume(level)
    socketio.emit("vision_state", {"volume": engine.volume})


@socketio.on("ui_set_mode")
def on_ui_set_mode(data):
    mode = data.get("mode")
    engine.set_mode(mode)
    socketio.emit("mode_changed", {"type": "mode_changed", "mode": engine.mode, "modeTitle": MODE_TITLES[engine.mode]})


def ensure_worker() -> None:
    global worker_started
    if worker_started:
        return
    worker_started = True
    socketio.start_background_task(camera_worker)


def camera_worker() -> None:
    global latest_frame, latest_state

    cap = cv2.VideoCapture(0)
    tracker: HandTracker | None = None
    if cap.isOpened():
        try:
            tracker = HandTracker(max_num_hands=2)
        except Exception as exc:
            tracker = None
            print(f"Hand tracker initialization failed: {exc}")

    while True:
        if not cap.isOpened() or tracker is None:
            placeholder = camera_placeholder()
            ok, encoded = cv2.imencode(".jpg", placeholder)
            with state_lock:
                latest_frame = encoded.tobytes() if ok else None
                latest_state = {
                    "mode": engine.mode,
                    "modeTitle": MODE_TITLES[engine.mode],
                    "volume": engine.volume,
                    "hands": [],
                    "events": [],
                    "cameraReady": False,
                    "fps": 0,
                    "message": "Camera is not available. Check permissions or device index.",
                }
            socketio.emit("vision_state", latest_state)
            time.sleep(1)
            continue

        ok, frame = cap.read()
        if not ok:
            time.sleep(0.05)
            continue

        hands, display = tracker.detect(frame)
        state = engine.process(hands)
        state["cameraReady"] = True
        state["fps"] = round(tracker.fps, 1)
        draw_web_overlay(display, state)
        ok, encoded = cv2.imencode(".jpg", display, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        if ok:
            with state_lock:
                latest_frame = encoded.tobytes()
                latest_state = state
                events_buffer.extend(state["events"])
            socketio.emit("vision_state", compact_state(state))
            for event in state["events"]:
                socketio.emit(event["type"], event)
        time.sleep(0.012)


def compact_state(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "mode": state["mode"],
        "modeTitle": state["modeTitle"],
        "volume": state["volume"],
        "hands": state["hands"],
        "events": [],
        "cameraReady": state["cameraReady"],
        "fps": state["fps"],
        "guitar": state.get("guitar", {}),
        "piano": state.get("piano", {}),
        "switchStatus": state.get("switchStatus", {}),
    }


def draw_web_overlay(frame, state: dict[str, Any]) -> None:
    height, width = frame.shape[:2]
    mode = state["mode"]
    if mode == "drums":
        for zone in DRUM_ZONES:
            draw_rect(frame, zone["rect"], width, height, zone["color"], zone["name"])
            hit_y = int(zone["hit_y"] * height)
            rx, _, rw, _ = zone["rect"]
            cv2.line(frame, (int(rx * width), hit_y), (int((rx + rw) * width), hit_y), (255, 255, 255), 3)
    elif mode == "piano":
        pass
    elif mode == "guitar":
        draw_guitar_controls(frame, state)

    cv2.rectangle(frame, (0, 0), (width, 54), (16, 20, 28), -1)
    status = state.get("switchStatus", {})
    title = status.get("text") if status.get("text") else state["modeTitle"]
    cv2.putText(frame, f"{title} | Volume {int(state['volume'] * 100)}% | FPS {state.get('fps', 0)}", (18, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)
    if status.get("active"):
        cv2.putText(frame, f"Switching {status.get('remaining', 0)}s", (width - 230, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.68, (120, 220, 255), 2)


def draw_guitar_controls(frame, state: dict[str, Any]) -> None:
    height, width = frame.shape[:2]
    guitar = state.get("guitar", {})
    root = guitar.get("root", "C")
    quality = guitar.get("quality", "Maj")
    for item in GUITAR_ROOT_GESTURES:
        active = item["root"] == root
        color = (88, 170, 255) if active else (170, 190, 210)
        draw_rect(frame, item["rect"], width, height, color, item["number"], filled=False, thickness=4 if active else 2)
        x, y, w, h = item["rect"]
        cv2.putText(frame, item["root"], (int((x + w * 0.52) * width), int((y + h * 0.72) * height)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
    wheel = GUITAR_QUALITY_WHEEL
    cx, cy = int(wheel["center"][0] * width), int(wheel["center"][1] * height)
    radius = int(wheel["radius"] * min(width, height))
    for i, item in enumerate(GUITAR_QUALITIES):
        angle = math.radians(i * 60)
        color = tuple(item["color"])
        cv2.ellipse(frame, (cx, cy), (radius, radius), 0, i * 60 - 30, i * 60 + 30, color, 3 if item["id"] == quality else 2)
        tx = int(cx + math.cos(angle) * radius * 0.70)
        ty = int(cy + math.sin(angle) * radius * 0.70)
        cv2.putText(frame, item["label"], (tx - 24, ty + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (235, 240, 245), 2)
    cv2.circle(frame, (cx, cy), radius, (235, 240, 245), 2)
    cv2.circle(frame, (cx, cy), int(radius * 0.38), (20, 24, 30), -1)
    cv2.putText(frame, f"{root}{'' if quality == 'Maj' else quality}", (cx - 80, cy + radius + 36), cv2.FONT_HERSHEY_SIMPLEX, 0.92, (255, 255, 255), 3)

def draw_rect(frame, rect, width: int, height: int, color, label: str, filled: bool = False, thickness: int = 2) -> None:
    x, y, w, h = rect
    p1 = (int(x * width), int(y * height))
    p2 = (int((x + w) * width), int((y + h) * height))
    draw_thickness = -1 if filled else thickness
    cv2.rectangle(frame, p1, p2, color, draw_thickness)
    if filled:
        cv2.rectangle(frame, p1, p2, (255, 255, 255), 2)
    cv2.putText(frame, label, (p1[0] + 8, p1[1] + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255) if sum(color) < 420 else (20, 20, 20), 2)


def camera_placeholder():
    import numpy as np

    frame = np.zeros((540, 960, 3), dtype=np.uint8)
    frame[:] = (26, 31, 42)
    cv2.putText(frame, "Camera unavailable", (285, 245), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (230, 235, 245), 2)
    cv2.putText(frame, "Run on a computer with camera permission enabled.", (210, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (170, 180, 195), 2)
    return frame


if __name__ == "__main__":
    import os

    if os.environ.get("GESTURE_SKIP_CAMERA_WORKER") != "1":
        ensure_worker()
    print("Gesture instrument web app: http://127.0.0.1:5000")
    socketio.run(app, host="127.0.0.1", port=5000, debug=False, allow_unsafe_werkzeug=True)
