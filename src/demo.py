"""Render the captioned demo video from saved results.

python src/demo.py work_folder ffmpeg      work_folder must hold jet.png, the aircraft view
"""

import base64
import csv
import functools
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from assemble import net_choice, read

D = Path(sys.argv[1])
gallery = json.loads(read("app/data/gallery.js")[13:-1])["gallery"]
um = json.loads(read("app/data/neural.js").split("=", 1)[1][:-1])


def masks(n):
    """Photograph, tree mask, U-Net mask and reference for one test image."""
    name, a, b, c = next(row for row in gallery if row[0] == n)
    raw, truth, trees, unet = [
        np.asarray(Image.open(io.BytesIO(base64.b64decode(v)))) for v in (a, b, c, um[n])
    ]

    def mark(mask, col):
        """Paint a mask over the photograph."""
        im = np.repeat(raw[:, :, None], 3, axis=2)
        im[mask] = col
        return Image.fromarray(im)

    return [
        Image.fromarray(raw).convert("RGB"),
        mark(trees >= 223, [255, 183, 96]),
        mark(unet >= net_choice()[1], [59, 230, 201]),
        mark(truth > 0, [255, 108, 150]),
    ]


def crop(n):
    """The same four images, cropped around the reference defect."""
    images = masks(n)
    a, b = map(np.asarray, [images[0], images[-1]])
    yy, xx = np.where((a != b).any(2))
    y = max(0, min(260, int(np.mean(yy)) - 70))
    return [v.crop((0, y, 160, y + 140)) for v in images]


sets = [crop("kos40/Part5.jpg"), crop("kos50/Part4.jpg")]
for i, imgs in enumerate(sets):
    for j, img in enumerate(imgs):
        img.save(D / f"crop{i}{j}.png")
if len(sys.argv) < 3:
    sys.exit()
ff = sys.argv[2]
p = subprocess.Popen(
    [
        ff,
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1280x720",
        "-r",
        "12",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-crf",
        "17",
        "-preset",
        "veryfast",
        "-threads",
        "4",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "demo.mp4",
    ],
    stdin=subprocess.PIPE,
)


@functools.lru_cache(None)
def font(size, bold):
    """A Windows system font at one size."""
    return ImageFont.truetype("C:/Windows/Fonts/segoeui" + ("b" if bold else "") + ".ttf", size)


mint = "#5ce3ce"
white = "#edf5ff"
gray = "#afc5d8"
gold = "#ffbc76"


def text(x, y, s, size=26, color=white, b=False):
    """Draw one line of text on the current frame."""
    dr.text((x, y), s, font=font(size, b), fill=color)


plane = Image.open(D / "jet.png").convert("RGB").crop((0, 45, 1040, 658)).resize((680, 401))


def tally(n, file):
    """Saved [tp, fp, fn] of one image."""
    r = next(
        r for r in csv.DictReader(open(file)) if r["condition"] == "Original" and r["image"] == n
    )
    return [int(r[k]) for k in ("tp", "fp", "fn")]


GOOD, HARD = "kos40/Part5.jpg", "kos50/Part4.jpg"
good, hard, tree = (
    tally(GOOD, "results/unet.csv"),
    tally(HARD, "results/unet.csv"),
    tally(HARD, "results/forest.csv"),
)
seeds = json.loads(read("results/seeds.json"))
ab = json.loads(read("results/ablation.json"))


def seed_mean(kind, cond):
    """Mean IoU of three training seeds."""
    return float(np.mean([r["test"][cond][3] for r in seeds["rows"] if r["kind"] == kind]))


metrics = [json.loads(read(f"results/{v}.json")) for v in ["forest", "unet"]]
titles = [
    "Where is the hidden damage?",
    "A surface defect, pixel by pixel",
    "What changed on unseen parts?",
    "Can training fix dim-light failures?",
    "A blind test on a new product",
    "Real ultrasound: where to probe next?",
    "Another lab, another material",
    "What does a dent say about hidden damage?",
    "What is still open?",
]
FRAMES = 72  # per scene, at 12 frames per second
scans = json.loads(read("app/data/scans.json"))
dent = json.loads(read("results/dent.json"))
blind = json.loads(read("results/blind.json"))
both = json.loads(read("results/combined.json"))
panel = json.loads(read("results/panel.json"))
published = json.loads(read("results/benchmark.json"))
from ultrasound import mapped

pick = next(
    i
    for i, d in enumerate(scans["demos"])
    if d["coupon"] == "3.2mm 12J" and d["cue"] == "Misleading"
)
real = scans["demos"][pick]
echo = np.array(real["e"])
path = {"Grid": scans["paths"]["Grid"]["24"], "Boundary": scans["paths"]["Boundary"][pick][:24]}


@functools.lru_cache(None)
def found(kind, n):
    """Damage map after the first n readings."""
    return (
        mapped(echo[None], np.array([path[kind][:n]]), scans["mapper"])[0]
        if n
        else np.zeros(256, bool)
    )


glass = json.loads(read("results/glass.json"))
glass_view = json.loads(read("app/data/glass.json"))

# The example is the panel whose two scores lie closest to the averages, not the best one.
both_kinds = np.array(
    [glass["strategies"]["simulated"][k]["24"]["iou"] for k in ("Grid", "Boundary")]
)
typical = np.abs(both_kinds - both_kinds.mean(1, keepdims=True)).sum(0).argmin()
panel_demo = glass_view["demos"][typical]


def glass_mean(kind):
    """Average overlap on the nine glass-fiber panels with 24 readings."""
    return float(np.mean(glass["strategies"]["simulated"][kind]["24"]["iou"]))


@functools.lru_cache(None)
def glass_map(kind, n):
    """Damage map of one glass-fiber panel after the first n readings."""
    if not n:
        return np.zeros(256, bool)
    route = glass_view["grid"]["24"] if kind == "Grid" else panel_demo["path"]
    return mapped(np.array([panel_demo["e"]]), np.array([route[:n]]), scans["mapper"])[0]


row = {x["name"]: x["mean"] for x in scans["table"]}
demo = json.loads(read("results/results.json"))["demos"][12]
for scene, title in enumerate(titles):
    for frame in range(FRAMES):
        im = Image.new("RGB", (1280, 720), "#091925")
        dr = ImageDraw.Draw(im)
        v = min(1, frame / 36)
        ease = v * v * (3 - 2 * v)
        text(
            60,
            32,
            "ARGUS    /    INSPECTION RESEARCH                                     "
            + str(scene + 1).zfill(2)
            + f"    /    {len(titles):02}",
            20,
            mint,
            True,
        )
        text(60, 83, title, 45, white, True)
        if scene in [0, 8]:
            im.paste(plane, (550, 155))
            lines = (
                ["Photographs of surfaces", "Measured dents", "Real ultrasound scans"]
                if not scene
                else [
                    "X-ray as the judge",
                    "Readings from a real probe",
                    "Photos that match the scans",
                ]
            )
            for j, s in enumerate(lines):
                text(60, 224 + 80 * j, s, 31, mint if frame > 10 * j else gray, True)
            cap = (
                "The aircraft is a drawing. The data comes from factory parts and lab specimens."
                if not scene
                else "ARGUS has never inspected an aircraft. It is an offline research prototype."
            )
        elif scene == 1:
            k = 0
            for i, (img, label) in enumerate(
                zip(sets[k], ["Photo", "Extra Trees", "U-Net", "Reference"])
            ):
                x = 60 + i * 294
                text(x, 183, label, 25, [white, gold, mint, "#ff90b4"][i], True)
                im.paste(sets[k][0].resize((272, 238)), (x, 237))
                w = int(ease * 272)
                if w:
                    im.paste(img.resize((272, 238)).crop((0, 0, w, 238)), (x, 237))
            text(
                60,
                501,
                [
                    "kos40 / Part5     •     Same crop across all four panels",
                    "kos50 / Part4     •     U-Net missed "
                    + f"{hard[2]} of {hard[0]+hard[2]} annotated pixels",
                ][k],
                23,
                gray,
            )
            cap = [
                f"The U-Net recovered {good[0]} of {good[0]+good[2]} annotated pixels across this full view.",
                f"Extra Trees found {tree[0]} of {sum(tree)-tree[1]} labeled pixels. U-Net found {hard[0]}.",
            ][k]
        elif scene in [2, 3]:
            keys = {2: ["Original"], 3: ["Original", "Dim", "Blur"]}[scene]
            text(60, 165, "MASK OVERLAP   /   IoU", 18, gray, True)
            bars = [
                ("Extra Trees", gold, lambda k: metrics[0][k][3]),
                ("U-Net", mint, lambda k: metrics[1][k][3]),
            ]
            if scene == 3:
                bars = [
                    bars[0],
                    ("Plain U-Net", "#8fb2cc", lambda k: seed_mean("plain", k)),
                    ("Lighting U-Net", mint, lambda k: seed_mean("robust", k)),
                ]
            step = 41 if scene != 3 else 33
            for j, key in enumerate(keys):
                y = (210 + j * 113) if scene != 3 else 200 + j * 125
                text(60, y + 15, key, 26, white, True)
                for i, (name, col, get) in enumerate(bars):
                    a = get(key)
                    x = 410
                    text(240, y + i * step, name, 21, col)
                    dr.rectangle(
                        (x, y + 5 + i * step, x + int(980 * a * ease), y + 25 + i * step), fill=col
                    )
                    text(
                        x + int(980 * a * ease) + 15,
                        y - 3 + i * step,
                        f"{100*a:.1f}%",
                        23,
                        white,
                        True,
                    )
            if scene == 2:
                text(
                    60,
                    375,
                    f"{100*(metrics[1]['Original'][3]-metrics[0]['Original'][3]):+.1f} percentage points",
                    47,
                    mint,
                    True,
                )
                text(
                    60,
                    454,
                    f"80 views of 10 held-out parts   /   95% paired interval   {100*ab['gain_ci'][0]:+.1f} to {100*ab['gain_ci'][1]:+.1f} points",
                    24,
                    gray,
                )
            cap = {
                2: "Overlap measures how closely the predicted mask matches the annotation.",
                3: f"Training on varied lighting raised dim-light overlap from {100*seed_mean('plain','Dim'):.1f}% to {100*seed_mean('robust','Dim'):.1f}%. Average of three seeds.",
            }[scene]
        elif scene == 4:
            text(60, 165, "MASK OVERLAP   /   IoU", 18, gray, True)
            avg = lambda k: float(np.mean([b[k]["iou"] for b in both]))
            larger = [r["iou"] for r in published if r["name"].startswith("pretrained")]
            groups = (
                (
                    "U-Net, locked before the test",
                    ("Original product", metrics[1]["Original"][3], "#8fb2cc"),
                    ("New product", blind["unet"]["iou"], mint),
                ),
                (
                    "Same network, trained on both products",
                    ("Original product", avg("ksdd"), "#8fb2cc"),
                    ("New product", avg("ksdd2"), mint),
                ),
                (
                    "Larger pretrained network, trained on the new product",
                    ("New product", float(np.mean(larger)), mint),
                ),
            )
            for j, (name, *bars) in enumerate(groups):
                text(60, 197 + 134 * j, name, 26, white, True)
                for i, (lab, a, col) in enumerate(bars):
                    y = 238 + 134 * j + 38 * i
                    text(60, y - 5, lab, 22, gray)
                    dr.rectangle((290, y, 290 + int(1100 * a * ease), y + 23), fill=col)
                    text(305 + int(1100 * a * ease), y - 7, f"{100*a:.1f}%", 25, white, True)
            cap = "1,004 test images. The locked model failed. The networks below it saw the new product in training."
        elif scene == 5:
            n = int(v * 24)
            for k, (kind, name) in enumerate(
                (("Grid", "Regular grid"), ("Boundary", "Follow the damage edge"))
            ):
                x0 = 62 + 440 * k
                text(x0, 160, name, 26, white, True)
                m = found(kind, n)
                for c in range(256):
                    l = x0 + c % 16 * 22
                    u = 205 + c // 16 * 22
                    dr.rectangle(
                        (l, u, l + 20, u + 20),
                        fill="#2fae9b" if m[c] else "#142e43",
                        outline="#ff88aa" if frame > 46 and real["y"][c] == "1" else None,
                    )
                for c in path[kind][:n]:
                    l = x0 + c % 16 * 22
                    u = 205 + c // 16 * 22
                    dr.ellipse(
                        (l + 5, u + 5, l + 15, u + 15),
                        fill="white" if echo[c] > 0.5 else "#0a1a26",
                        outline="white",
                    )
            text(950, 205, f"{n} / 24", 44, mint, True)
            text(950, 260, "readings", 24, gray)
            if frame > 46:
                text(950, 330, "Average overlap", 22, gray)
                text(950, 362, f"Grid   {row['Regular grid']:.3f}", 28, white, True)
                text(950, 402, f"Edge   {row['Edge search']:.3f}", 28, mint, True)
                text(950, 455, "six impacted coupons", 20, gray)
                text(950, 490, "pink = 2018 scan", 20, "#ff88aa")
            cap = f"On a stiffened panel the gain was not confirmed ({panel['edge_minus']['Grid']['mean']:+.3f}). After an echo-reading fix: {json.loads(read('results/structure.json'))['strategies']['edge_minus_grid']['mean']:+.3f}, not blind."
        elif scene == 6:
            n = int(v * 24)
            routes = {"Grid": glass_view["grid"]["24"], "Boundary": panel_demo["path"][:24]}
            for k, (kind, name) in enumerate(
                (("Grid", "Regular grid"), ("Boundary", "Follow the damage edge"))
            ):
                x0 = 62 + 440 * k
                text(x0, 160, name, 26, white, True)
                m = glass_map(kind, n)
                for c in range(256):
                    l, u = x0 + c % 16 * 22, 205 + c // 16 * 22
                    dr.rectangle((l, u, l + 20, u + 20), fill="#2fae9b" if m[c] else "#142e43")
                for c in routes[kind][:n]:
                    l, u = x0 + c % 16 * 22, 205 + c // 16 * 22
                    dot = "white" if panel_demo["e"][c] > 0.5 else "#0a1a26"
                    dr.ellipse((l + 5, u + 5, l + 15, u + 15), fill=dot, outline="white")
                line = [(x0 + 22 * x, 205 + 22 * y) for x, y in panel_demo["outline"]]
                inside = Image.new("L", im.size, 0)
                ImageDraw.Draw(inside).line([*line, line[0]], fill=255, width=3)
                window = (x0, 205, x0 + 352, 557)
                im.paste(Image.new("RGB", (352, 352), "#ff88aa"), window[:2], inside.crop(window))
            text(950, 205, f"{n} / 24", 44, mint, True)
            text(950, 260, "simulated readings", 24, gray)
            if frame > 46:
                text(950, 330, "Average overlap", 22, gray)
                text(950, 362, f"Grid   {glass_mean('Grid'):.3f}", 28, white, True)
                text(950, 402, f"Edge   {glass_mean('Boundary'):.3f}", 28, mint, True)
                wins = glass["compare"]["simulated"]["24"]["wins"]
                text(950, 455, f"ahead on {wins} of 9 panels", 20, gray)
                text(950, 490, "pink = traced damage", 20, "#ff88aa")
            cap = "Rules locked first, scored once. The outlines are real, the probe readings are simulated."
        elif scene == 7:
            for k, (key, name) in enumerate(
                (("Depth", "Dent depth only"), ("Shape, familiar thickness", "Full dent shape"))
            ):
                x0 = 70 + 440 * k
                text(x0, 160, name, 26, white, True)
                dr.line((x0, 210, x0, 560, x0 + 370, 560), fill=gray, width=2)
                dr.line((x0, 560, x0 + 370, 210), fill=gold, width=2)
                for t, q in list(zip(dent["true"], dent["pred"]["B|" + key]["p"]))[
                    : int(ease * len(dent["true"]))
                ]:
                    cx = x0 + 18.5 * min(t, 20)
                    cy = 560 - 17.5 * min(q, 20)
                    dr.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=mint)
                if frame > 36:
                    text(950, 230 + 130 * k, name, 22, gray)
                    text(
                        950,
                        260 + 130 * k,
                        f"{dent['B']['models'][key]['mae']:.2f} mm error",
                        30,
                        [white, mint][k],
                        True,
                    )
            text(950, 500, "113 test coupons", 20, gray)
            cap = "Up is the estimate, right is the measurement. The gain vanished at a plate thickness it had never seen."
        text(60, 590, cap, 24, white)
        text(
            60,
            652,
            "KolektorSDD, KolektorSDD2: ViCoS + Kolektor (CC BY-NC-SA 4.0)   |   Ultrasound: Cranfield   |   Glass fiber: Castro et al.   |   Dents: Hasebe et al., Han et al. (CC BY 4.0)",
            15,
            gray,
        )
        dr.rectangle(
            (0, 712, int(1280 * (scene * FRAMES + frame + 1) / (FRAMES * len(titles))), 719),
            fill=mint,
        )
        p.stdin.write(im.tobytes())
p.stdin.close()
assert p.wait() == 0
