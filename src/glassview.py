"""Prepare the glass-panel replay from the finished test. Does not rescore anything.

python src/glassview.py    writes app/data/glass.json
"""

import json
from pathlib import Path

import numpy as np

import glass
import ultrasound as us
from assemble import read

SEED = 61  # the seed of the locked test
SOURCE = "data/glass_outlines.json"


def placements(masks, seed):
    """Repeat the random draws of glass.panels to learn where each scored window was."""
    rng = np.random.default_rng(seed)
    pool = glass.readings()
    out = []
    for name, m in masks.items():
        got = 0
        while got < glass.PLACES:
            i, j = rng.integers(0, glass.SIDE - glass.WINDOW + 1, 2)
            w = m[i : i + glass.WINDOW, j : j + glass.WINDOW]
            s = w.reshape(16, glass.CELL, 16, glass.CELL).mean((1, 3))
            turns, flip = int(rng.integers(4)), int(rng.choice([-1, 1]))
            s = np.rot90(s, turns)[:, ::flip]
            if (s >= 0.5).sum() < 3:
                continue
            b = glass.context(s)
            for k in range(6):
                rng.choice(pool[k], (b == k).sum())
            out.append((name, int(i), int(j), turns, flip))
            got += 1
    return out


def moved(outline, place):
    """The traced outline in cells of one scan window: column, row."""
    _, i, j, turns, flip = place
    u = (outline[:, 0] / glass.STEP - j) / glass.CELL
    v = (outline[:, 1] / glass.STEP - i) / glass.CELL
    for _ in range(turns):
        u, v = v, 16 - u
    return np.c_[u if flip == 1 else 16 - u, v]


def main():
    """Save, for each panel, the placement whose two scores sit closest to that panel's averages."""
    res = json.loads(read("results/glass.json"))
    S = json.loads(read("results/ussettings.json"))
    masks = glass.load(SOURCE)
    E, Y, ideal, who = glass.panels(masks, glass.readings(), SEED)
    places = placements(masks, SEED)
    assert [p[0] for p in places] == list(who)
    traces = json.loads(read(SOURCE))["traces"].values()
    blank = np.zeros(E.shape)
    routes = {k: us.run(E, blank, k, S[k], 48) for k in ("Boundary",)}
    early = {
        "Grid": us.run(E, blank, "Grid", {}, 24),
        "Boundary": us.run(E, blank, "Boundary", S["Boundary"], 24),
    }
    scores = {k: us.iou(us.mapped(E, p, S["mapper"]), Y) for k, p in early.items()}
    assert (routes["Boundary"][:, :24] == early["Boundary"]).all()
    saved = res["strategies"]["simulated"]
    demos = []
    for n, name in enumerate(res["specimens"]):
        for k, s in scores.items():
            assert abs(s[who == name].mean() - saved[k]["24"]["iou"][n]) < 1e-9
        gap = sum((s - saved[k]["24"]["iou"][n]) ** 2 for k, s in scores.items())
        pick = int(np.where(who == name, gap, np.inf).argmin())
        t = next(t for t in traces if t["group"] == f"G{n + 1}")
        line = moved(np.array(t["boundary_px"], float) * t["mm_per_px"], places[pick])
        demos.append(
            dict(
                name=name,
                e=E[pick].round(3).tolist(),
                y="".join(str(int(v)) for v in Y[pick]),
                outline=line.round(2).tolist(),
                path=routes["Boundary"][pick].tolist(),
                check={k: round(float(s[pick]), 6) for k, s in scores.items()},
            )
        )
    grid = {str(n): us.grid_ids(n) for n in (12, 24, 48)}
    Path("app/data/glass.json").write_text(
        json.dumps(dict(demos=demos, grid=grid), separators=(",", ":")), newline="\n"
    )


if __name__ == "__main__":
    main()
