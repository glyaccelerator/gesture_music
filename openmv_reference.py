"""
OpenMV reference script for the project report.

This file is not used by the desktop demo. It shows how the same idea can be
explained with OpenMV: threshold a colored fingertip marker, find blobs in ROIs,
then send gesture events through UART.
"""

import sensor
import image
import time
from pyb import UART


sensor.reset()
sensor.set_pixformat(sensor.RGB565)
sensor.set_framesize(sensor.QVGA)
sensor.skip_frames(time=2000)
sensor.set_auto_gain(False)
sensor.set_auto_whitebal(False)

uart = UART(3, 115200)
clock = time.clock()

# Tune this LAB threshold in OpenMV IDE for the actual fingertip marker color.
RED_MARKER = (20, 80, 20, 80, 10, 70)

ROIS = {
    "kick": (20, 150, 75, 70),
    "snare": (120, 130, 80, 70),
    "hihat": (230, 145, 70, 65),
}

last_y = {}
last_t = time.ticks_ms()


while True:
    clock.tick()
    img = sensor.snapshot()
    now = time.ticks_ms()
    dt = max(1, time.ticks_diff(now, last_t)) / 1000

    for name, roi in ROIS.items():
        img.draw_rectangle(roi, color=(255, 255, 255))
        blobs = img.find_blobs([RED_MARKER], roi=roi, pixels_threshold=25, area_threshold=25, merge=True)
        if not blobs:
            continue
        blob = max(blobs, key=lambda item: item.pixels())
        cx, cy = blob.cx(), blob.cy()
        img.draw_cross(cx, cy, color=(255, 0, 0))
        previous = last_y.get(name)
        if previous is not None:
            speed = (cy - previous) / dt
            if speed > 95:
                uart.write("DRUM:%s\n" % name)
        last_y[name] = cy

    last_t = now
