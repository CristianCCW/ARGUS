"""Edge search against the grid on impacted glass-fibre panels. Protocol: protocols/GLASS_TEST.md

    python src/glass.py rehearse                       made-up shapes only, prints and saves nothing
    python src/glass.py run delamination_traces.json   score the nine traced outlines once

The outlines are real. The readings are simulated, because the dataset has no ultrasound of the damage.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import ultrasound as us

LAMINATES = ["CP", "PB2", "PB3", "PB4", "PB6", "BI6", "BI10", "BI14", "BI18"]
KINDS = ["Grid", "Boundary", "Coverage", "Bayesian"]
STEP = 0.25  # mm per raster point
SIDE = 560  # the 140 mm specimen
CELL = 25  # 6.25 mm, so that 16 cells cover the 100 mm test window
WINDOW = 16 * CELL
PLACES = 40
NEEDED = 8


def context(share):
    """Bin of each cell: its own damaged share, and whether its eight neighbours agree."""
    p = np.pad(share, 1, mode="edge")
    h, w = share.shape
    near = sum(p[i : i + h, j : j + w] for i in range(3) for j in range(3)) - share
    near = near / 8
    b = np.full(share.shape, 2)
    b[share >= 0.5] = 3
    b[(share == 0) & (near > 0)] = 1
    b[(share == 0) & (near == 0)] = 0
    b[(share == 1) & (near < 1)] = 4
    b[(share == 1) & (near == 1)] = 5
    return b


def readings():
    """Real echo readings of the three development coupons, sorted by the context of their cell."""
    d = np.load("data/usmaps.npz")
    pool = [[] for _ in range(6)]
    for c in us.DEV:
        n, r, _ = us.pair(d[c + "|new"], d[c + "|old"])
        e = us.cells(n, "point")
        b = context(us.cells(us.reference(r).astype(float), "share"))
        for k in range(6):
            pool[k].append(e[b == k])
    return [np.concatenate(v) for v in pool]


def raster(outline):
    """Outline in millimetres from the image corner, filled on the 140 mm specimen."""
    im = Image.new("1", (SIDE, SIDE))
    ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in outline / STEP], fill=1)
    return np.asarray(im).astype(float)


def panels(masks, pool, seed):
    """Random placements of the scan window on each specimen, always inside the specimen."""
    rng = np.random.default_rng(seed)
    E = []
    Y = []
    who = []
    ideal = []
    for name, m in masks.items():
        got = 0
        tries = 0
        while got < PLACES and tries < 4000:
            tries += 1
            i, j = rng.integers(0, SIDE - WINDOW + 1, 2)
            w = m[i : i + WINDOW, j : j + WINDOW]
            s = w.reshape(16, CELL, 16, CELL).mean((1, 3))
            s = np.rot90(s, rng.integers(4))[:, :: rng.choice([-1, 1])]
            if (s >= 0.5).sum() < 3:
                continue
            b = context(s)
            e = np.zeros((16, 16))
            for k in range(6):
                e[b == k] = rng.choice(pool[k], (b == k).sum())
            E.append(e.ravel())
            Y.append((s >= 0.5).ravel())
            ideal.append(s.ravel())
            who.append(name)
            got += 1
    return np.array(E), np.array(Y), np.array(ideal), np.array(who)


def travel(path):
    """Straight-line probe travel in millimetres, first reading to last."""
    p = us.xy[path]
    return np.linalg.norm(np.diff(p, axis=1), axis=2).sum(1) * CELL * STEP


def compare(a, b):
    """Mean difference, bootstrap interval over specimens, and wins."""
    q = np.array(a) - np.array(b)
    idx = np.random.default_rng(5).integers(0, len(q), (10000, len(q)))
    lo, hi = np.percentile(q[idx].mean(1), [2.5, 97.5])
    return dict(mean=float(q.mean()), low=float(lo), high=float(hi), wins=int((q > 0).sum()))


def score(masks, seed=61):
    """Every strategy on every specimen, with the settings frozen on the carbon coupons."""
    S = json.loads(Path("results/ussettings.json").read_text())
    E, Y, ideal, who = panels(masks, readings(), seed)
    names = [n for n in masks if (who == n).sum() == PLACES]
    O = np.zeros(E.shape)
    mean = lambda v: [float(v[who == n].mean()) for n in names]
    out = dict(
        specimens=names,
        dropped=[n for n in masks if n not in names],
        area_mm2=[float(masks[n].sum() * STEP**2) for n in names],
        damaged_cells=mean(Y.sum(1)),
        full_scan=mean(us.iou(E > 0.5, Y)),
        strategies={},
    )
    rng = np.random.default_rng(seed + 1)
    bad = np.where(rng.random(E.shape) < 0.1, rng.random(E.shape), E)
    for name, X in (("simulated", E), ("ideal", ideal), ("one in ten bad", bad)):
        out["strategies"][name] = {}
        for kind in KINDS:
            r = {}
            for n in (12, 24, 48):
                path = us.run(X, O, kind, S[kind], n)
                r[str(n)] = dict(
                    iou=mean(us.iou(us.mapped(X, path, S["mapper"]), Y)), travel=mean(travel(path))
                )
            out["strategies"][name][kind] = r
    t = out["strategies"]
    out["compare"] = {
        name: {
            n: compare(t[name]["Boundary"][n]["iou"], t[name]["Grid"][n]["iou"])
            for n in ("12", "24", "48")
        }
        for name in t
    }
    c = out["compare"]["simulated"]["24"]
    out["confirmed"] = bool(len(names) == 9 and c["low"] > 0 and c["wins"] >= NEEDED)
    return out


def show(r):
    """Print the main numbers."""
    for name, t in r["strategies"].items():
        for k in KINDS:
            print(
                f"{name:14s} {k:9s}",
                " ".join(f"{n}: {np.mean(t[k][n]['iou']):.3f}" for n in ("12", "24", "48")),
                f"| {np.mean(t[k]['24']['travel']):.0f} mm at 24",
            )
        print(
            "  edge minus grid",
            {n: np.round(list(v.values()), 3) for n, v in r["compare"][name].items()},
        )
    print("confirmed", r["confirmed"], "| dropped", r["dropped"])


def made_up(seed):
    """Nine invented outlines: ellipses with a wavy edge, 25 to 90 mm long, near the middle."""
    rng = np.random.default_rng(seed)
    t = np.linspace(0, 2 * np.pi, 100, endpoint=False)
    out = {}
    for name in LAMINATES:
        a = rng.uniform(25, 90) / 2
        b = a * rng.uniform(0.5, 1)
        r = 1 + rng.uniform(0, 0.2) * np.cos(rng.integers(2, 6) * t + rng.uniform(0, 6))
        x, y = a * r * np.cos(t), b * r * np.sin(t)
        g = rng.uniform(0, np.pi)
        turned = np.c_[x * np.cos(g) - y * np.sin(g), x * np.sin(g) + y * np.cos(g)]
        out[name] = raster(turned + 70 + rng.normal(0, 3, 2))
    return out


def load(file):
    """The nine traced outlines in millimetres."""
    traces = json.loads(Path(file).read_text(encoding="utf-8"))["traces"]
    found = {}
    for t in traces.values():
        g = int("".join(ch for ch in str(t["group"]) if ch.isdigit()))
        found[LAMINATES[g - 1]] = raster(np.array(t["boundary_px"], float) * float(t["mm_per_px"]))
    assert sorted(found) == sorted(LAMINATES), sorted(found)
    return {n: found[n] for n in LAMINATES}


def rehearse():
    """Run the whole program on invented shapes."""
    for seed in (1, 2):
        show(score(made_up(seed)))


def main(file):
    """Score the traced outlines. Refuses to run twice."""
    out = Path("results/glass.json")
    assert not out.exists(), "The glass panels have already been scored"
    r = dict(
        source="10.5281/zenodo.24338325, 04_failure_analysis/traces_2d/delamination_traces.json",
        sha256=hashlib.sha256(Path(file).read_bytes()).hexdigest(),
        readings="simulated",
        **score(load(file)),
    )
    out.write_text(json.dumps(r, indent=1))
    show(r)


if __name__ == "__main__":
    rehearse() if sys.argv[1] == "rehearse" else main(sys.argv[2])
