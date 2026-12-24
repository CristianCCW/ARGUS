"""Edge search that counts probe travel. Protocol: protocols/TRAVEL_TEST.md

    python src/travel.py develop   choose settings on the three development coupons
    python src/travel.py test      score the six test coupons once -> results/travel.json

Cost of a scan, in mm of probe travel:  readings x R + distance moved.
R is how far the probe could have moved in the time one reading takes.
"""

import itertools
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import ultrasound as U
from xray import gap

READING_COSTS = (2, 5, 10, 20, 50)  # mm of travel per reading
PRIMARY = "10|24"  # reading cost 10 mm, budget of the published 24-point grid
LONGEST = 96  # readings simulated per window
PENALTIES = (0, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12)  # score lost per cell of travel
GRIDS = [(r, c) for r in range(2, 17) for c in range(2, 17) if r * c <= LONGEST]


def load(coupons, seed):
    """Damaged windows only. Echo gates come from the healthy strip alone."""
    strip, original = np.load("data/stripmaps.npz"), U.load_coupon

    def coupon(d, c):
        fine = U.resample(U.loss(strip[c], False), U.PITCH["new"])
        return U.cells(fine, "point"), original(d, c)[1]

    U.load_coupon = coupon
    try:
        e, y, _, who = U.panels(np.load("data/usmaps.npz"), coupons, 40, seed)
    finally:
        U.load_coupon = original
    keep = np.array([m != "Clean" for _, m in who])
    return e[keep], y[keep], [w for w in who if w[1] != "Clean"]


def edge_path(e, s, penalty, n=LONGEST, seed=0):
    """ultrasound.run for "Boundary", minus a penalty for every cell of travel."""
    count = len(e)
    rows = np.arange(count)
    jitter = np.random.default_rng(seed).random((count, 256)) * 1e-4
    gp = U.GP([np.zeros((count, 256))], s["ell"], steps=n)
    path = np.zeros((count, n), int)
    seen = np.zeros((count, 256), bool)
    near = np.full((count, 256), 25.0)
    for k in range(n):
        score = s["k"] * np.sqrt(gp.var()) - np.abs(gp.m[0] - s["cut"])
        score = score + 0.01 * np.minimum(near, 8) + jitter
        if k:
            score = score - penalty * U.D[path[:, k - 1]]
        score[seen] = -np.inf
        i = score.argmax(1)
        path[:, k] = i
        seen[rows, i] = True
        near = np.minimum(near, U.D[i])
        gp.add(i, e[rows, i].astype("f4"))
    return path


def grid_path(r, c):
    """An r x c grid walked back and forth along its shorter total route."""
    rows = [int((i + 0.5) * 16 / r) for i in range(r)]
    cols = [int((j + 0.5) * 16 / c) for j in range(c)]
    across = [(i, j) for a, i in enumerate(rows) for j in (cols if a % 2 == 0 else cols[::-1])]
    down = [(i, j) for a, j in enumerate(cols) for i in (rows if a % 2 == 0 else rows[::-1])]
    walks = [np.array([16 * i + j for i, j in w]) for w in (across, down)]
    return min(walks, key=lambda p: distance(p[None])[0, -1])


def distance(path):
    """Millimetres moved by the time each reading is taken. Cells are 2 mm."""
    step = 2 * np.linalg.norm(np.diff(U.xy[path], axis=1), axis=2)
    return np.concatenate([np.zeros((len(path), 1)), step.cumsum(1)], 1)


def readings(path, cost, budget):
    """How many readings each window can afford."""
    spent = distance(path) + cost * np.arange(1, path.shape[1] + 1)
    return (spent <= budget + 1e-9).sum(1)


def overlap(e, y, path, stops, mapper):
    """IoU of each window's map at each of several stopping points, with the shared mapper."""
    gp = U.GP([np.zeros(e.shape)], mapper["ell"], steps=path.shape[1])
    rows = np.arange(len(e))
    out = np.full((len(stops), len(e)), np.nan)
    for k in range(max(s.max() for s in stops)):
        gp.add(path[:, k], e[rows, path[:, k]].astype("f4"))
        done = [s == k + 1 for s in stops]
        if any(d.any() for d in done):
            score = U.iou(gp.m[0] >= mapper["cut"], y)
            for o, d in zip(out, done):
                o[d] = score[d]
    assert np.isfinite(out).all(), "a window could not afford one reading"
    return out


def cases():
    """Every reading cost with the budget of the published 24- and 48-point grids."""
    out = {}
    for cost, n in itertools.product(READING_COSTS, (24, 48)):
        moved = distance(grid_path(*{24: (4, 6), 48: (6, 8)}[n])[None])[0, -1]
        out[f"{cost}|{n}"] = (cost, moved + n * cost)
    return out


def by_coupon(v, who, coupons):
    return U.group(v, who, coupons).mean(1)


def edge_scores(e, y, who, coupons, settings, penalty):
    path = edge_path(e, settings["Boundary"], penalty)
    stops = [readings(path, *c) for c in cases().values()]
    assert max(s.max() for s in stops) < LONGEST, "simulate more readings"
    scores = overlap(e, y, path, stops, settings["mapper"])
    moved = [distance(path)[np.arange(len(e)), s - 1].mean() for s in stops]
    return {
        name: dict(iou=by_coupon(v, who, coupons), readings=float(s.mean()), moved=float(m))
        for name, v, s, m in zip(cases(), scores, stops, moved)
    }


def grid_scores(e, y, who, coupons, settings, shape):
    """IoU of a complete grid. It does not depend on cost, only on whether it fits."""
    path = grid_path(*shape)
    full = np.repeat(path[None], len(e), 0)
    v = overlap(e, y, full, [np.full(len(e), len(path))], settings["mapper"])[0]
    return by_coupon(v, who, coupons), float(distance(path[None])[0, -1])


def develop():
    """For every case pick the best travel penalty, and the best grid that fits the budget."""
    settings = json.loads(Path("results/ussettings.json").read_text())
    e, y, who = load(U.DEV, 11)
    edge = {p: edge_scores(e, y, who, U.DEV, settings, p) for p in PENALTIES}
    grid = {g: grid_scores(e, y, who, U.DEV, settings, g) for g in GRIDS}
    chosen = {}
    for name, (cost, budget) in cases().items():
        fits = [g for g in GRIDS if g[0] * g[1] * cost + grid[g][1] <= budget + 1e-9]
        p = max(PENALTIES, key=lambda q: edge[q][name]["iou"].mean())
        g = max(fits, key=lambda q: grid[q][0].mean())
        chosen[name] = dict(
            budget=budget,
            penalty=p,
            grid=g,
            dev_edge=float(edge[p][name]["iou"].mean()),
            dev_plain=float(edge[0][name]["iou"].mean()),
            dev_grid=float(grid[g][0].mean()),
        )
        print(name, chosen[name])
    Path("results/travelsettings.json").write_text(json.dumps(chosen, indent=1) + "\n")


def sign_flip(d):
    """Exact one-sided p-value for paired gains."""
    total = sum(d) - 1e-12
    flips = itertools.product((1, -1), repeat=len(d))
    return sum(sum(s * x for s, x in zip(f, d)) >= total for f in flips) / 2 ** len(d)


def score(seed=23, names=None):
    """The test coupons, with the settings chosen on development coupons."""
    settings = json.loads(Path("results/ussettings.json").read_text())
    chosen = json.loads(Path("results/travelsettings.json").read_text())
    e, y, who = load(U.TEST, seed)
    chosen = {k: v for k, v in chosen.items() if names is None or k in names}
    needed = {0} | {c["penalty"] for c in chosen.values()}
    edge = {p: edge_scores(e, y, who, U.TEST, settings, p) for p in sorted(needed)}
    out = dict(coupons=U.TEST, primary=PRIMARY, cases={})
    for name, c in chosen.items():
        grid, moved = grid_scores(e, y, who, U.TEST, settings, c["grid"])
        aware, plain = edge[c["penalty"]][name], edge[0][name]
        pack = lambda r: dict(r, iou=r["iou"].tolist(), mean=float(r["iou"].mean()))
        out["cases"][name] = dict(
            budget=c["budget"],
            penalty=c["penalty"],
            shape=c["grid"],
            aware=pack(aware),
            plain=pack(plain),
            grid=pack(dict(iou=grid, readings=c["grid"][0] * c["grid"][1], moved=moved)),
            aware_minus_grid=dict(
                gap(aware["iou"], grid), p=sign_flip((aware["iou"] - grid).tolist())
            ),
            aware_minus_plain=gap(aware["iou"], plain["iou"]),
        )
    g = out["cases"][PRIMARY]["aware_minus_grid"]
    out["holds"] = bool(g["ci"][0] > 0 and g["wins"] >= 5 and g["p"] < 0.05)
    return out


def redraw(seed):
    """The primary comparison on another random draw of windows."""
    return score(seed, [PRIMARY])["cases"][PRIMARY]["aware_minus_grid"]


def test():
    assert not Path("results/travel.json").exists(), "The test coupons have already been scored"
    out = score()
    with ProcessPoolExecutor(3) as pool:
        again = list(pool.map(redraw, range(2000, 2040)))
    gains = [r["mean"] for r in again]
    wins = [r["wins"] for r in again]
    out["redraws"] = dict(draws=40, low=min(gains), high=max(gains), fewest_wins=min(wins))
    Path("results/travel.json").write_text(json.dumps(out, indent=1) + "\n")
    for name, c in out["cases"].items():
        print(
            name,
            {k: round(c[k]["mean"], 3) for k in ("aware", "plain", "grid")},
            c["aware_minus_grid"],
        )
    print(out["redraws"])
    print("HOLDS" if out["holds"] else "DOES NOT HOLD")


if __name__ == "__main__":
    dict(develop=develop, test=test)[sys.argv[1]]()
