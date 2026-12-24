"""Draw figures/scan_compare.png: the same coupon read on a grid and along the damage edge.

python src/scanfig.py
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ultrasound import iou, mapped

CELL, GAP, TOP = 24, 46, 78
INK, QUIET, BACK = "#1a3542", "#5b7482", "white"
HEALTHY, DAMAGE, REFERENCE = "#e3ebef", "#2fae9b", "#d6336c"


def typical(scans):
    """The coupon whose two scores sit closest to the published averages."""
    mean = {row["name"]: row["mean"] for row in scans["table"]}
    edge = np.array(scans["check"]["Boundary"]) - mean["Edge search"]
    grid = np.array(scans["check"]["Grid"]) - mean["Regular grid"]
    return int(np.hypot(edge, grid).argmin())


def draw_map(canvas, left, title, note, filled, truth, path, echo):
    """One 16 x 16 map with its readings, and the reference damage outlined."""
    canvas.text((left, 8), title, fill=INK, font=ImageFont.load_default(24))
    canvas.text((left, 42), note, fill=QUIET, font=ImageFont.load_default(18))
    for cell in range(256):
        x, y = left + cell % 16 * CELL, TOP + cell // 16 * CELL
        box = (x, y, x + CELL - 2, y + CELL - 2)
        outline = REFERENCE if truth[cell] else None
        canvas.rectangle(box, fill=DAMAGE if filled[cell] else HEALTHY, outline=outline, width=2)
    for cell in path:
        x, y = left + cell % 16 * CELL + 11, TOP + cell // 16 * CELL + 11
        fill = "white" if echo[cell] > 0.5 else INK
        canvas.ellipse((x - 5, y - 5, x + 5, y + 5), fill=fill, outline=INK)


def main():
    scans = json.loads(Path("app/data/scans.json").read_text())
    case = typical(scans)
    demo = scans["demos"][case]
    echo = np.array(demo["e"])
    truth = np.array(list(demo["y"])) == "1"
    width = 3 * 16 * CELL + 2 * GAP
    picture = Image.new("RGB", (width, TOP + 16 * CELL + 66), BACK)
    canvas = ImageDraw.Draw(picture)
    paths = [scans["paths"]["Grid"]["24"], scans["paths"]["Boundary"][case][:24]]
    for k, (title, path) in enumerate(zip(("Regular grid", "Follow the damage edge"), paths)):
        found = mapped(echo[None], np.array([path]), scans["mapper"])[0]
        note = f"24 of 256 readings, overlap {iou(found[None], truth[None])[0]:.2f}"
        left = k * (16 * CELL + GAP)
        draw_map(canvas, left, title, note, found, truth, path, echo)
    left = 2 * (16 * CELL + GAP)
    draw_map(canvas, left, "Reference", "separate complete scan", truth, truth, [], echo)
    coupon = demo["coupon"].rstrip("AB").replace("mm", " mm plate,")
    legend = (
        "Green: mapped damage. Pink outline: reference damage. Dots: readings, white on damage."
    )
    lines = [
        f"Measured coupon, {coupon} impact, chosen because its scores sit closest to the averages.",
        legend + " The map wraps from top to bottom.",
    ]
    for row, line in enumerate(lines):
        place = (0, TOP + 16 * CELL + 12 + 24 * row)
        canvas.text(place, line, fill=QUIET, font=ImageFont.load_default(17))
    picture.save("figures/scan_compare.png")
    print(demo["coupon"], demo["cue"])


if __name__ == "__main__":
    main()
