"""Skeptical-review checks on ARGUS 9. Exploratory: every specimen here had been scored before.

No ARGUS setting, model or cutoff is changed. One variant per question, fixed before it was run.
    python src/review.py strip Dataset_WP2_cranfield.zip   writes data/stripmaps.npz (needs the raw scans)
    python src/review.py                                   writes results/review.json
"""

import csv
import itertools
import json
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import hilbert

import ultrasound as U

S = json.loads(Path("results/ussettings.json").read_text())
STRIP = slice(3, 18)  # the healthy reference strip ultrasound.loss() already uses


def load(name):
    return json.loads(Path(f"results/{name}.json").read_text())


def sign_flip(d):
    """Exact one-sided p-value: are these paired gains larger than random signs would give?"""
    total = sum(d) - 1e-12
    flips = itertools.product((1, -1), repeat=len(d))
    return sum(sum(s * x for s, x in zip(f, d)) >= total for f in flips) / 2 ** len(d)


def gain(edge, grid):
    d = np.asarray(edge) - np.asarray(grid)
    return dict(
        mean=float(d.mean()), wins=int((d > 0).sum()), sites=len(d), p=sign_flip(d.tolist())
    )


def strip_backwall(raw, thin):
    """ultrasound.backwall for the 2020 scan, but the gate is set from the healthy strip alone."""
    env = np.abs(hilbert(raw - raw.mean(1, keepdims=True), axis=1))
    med = np.median(env[STRIP], (0, 2))
    front = int(med[:200].argmax())
    lo = front + 100
    back = lo + int(med[lo:].argmax())
    r = int(0.12 * (back - front)) + 8
    return env[:, back - r : back + r].max(1).T.astype("f4")


def strip_one(job):
    path, coupon = job
    with zipfile.ZipFile(path) as z:
        tag = U.COUPONS[coupon][0]
        name = next(n for n in z.namelist() if n.endswith(".csv") and tag in n)
        return coupon, strip_backwall(U.read_csv(z, name), coupon[:3] == "1.6")


def strip(path):
    with ProcessPoolExecutor(3) as pool:
        maps = dict(pool.map(strip_one, [(path, c) for c in U.COUPONS]))
    np.savez_compressed("data/stripmaps.npz", **maps)


def score(data, seed):
    """Coupon-level IoU of the grid and edge search on fresh random windows."""
    return both(*U.panels(data, U.TEST, 40, seed))


def both(e, y, o, who):
    run = lambda k: U.evaluate(e, y, o, who, k, S[k], S["mapper"], U.TEST)
    return {k: run(k) for k in ("Grid", "Boundary")}


def same_windows(data, maps):
    """The published windows, and the same windows cut from other maps of the coupons.

    Drawing a window looks at its echoes, so other echoes would also change which windows are drawn.
    Here the published echoes choose the windows, and each cell carries its number so that it can be
    looked up in the other map. The number is negative where the echo is below the 0.5 that is tested.
    """
    original = U.load_coupon

    def numbered(d, c):
        e, truth = original(d, c)
        number = np.arange(1, e.size + 1).reshape(e.shape)
        return np.where(e > 0.5, number, -number), truth

    published = U.panels(data, U.TEST, 40, 23)
    U.load_coupon = numbered
    try:
        number, *rest = U.panels(data, U.TEST, 40, 23)
    finally:
        U.load_coupon = original
    assert all(np.array_equal(a, b) for a, b in zip(published[1:], rest))
    flat = {c: m.ravel() for c, m in maps.items()}
    echoes = [flat[c][np.abs(n) - 1] for n, (c, _) in zip(number, rest[2])]
    return published, (np.array(echoes), *rest)


def calibration(data):
    """Same truth, windows and strategies. Only the 2020 gate no longer sees the damaged area."""
    raw = np.load("data/stripmaps.npz")
    maps = {c: U.cells(U.resample(U.loss(raw[c], False), U.PITCH["new"]), "point") for c in U.TEST}
    base, new = (both(*w) for w in same_windows(data, maps))
    out = {
        n: gain(r["Boundary"][0].mean(1), r["Grid"][0].mean(1))
        for n, r in (("published", base), ("strip_only", new))
    }
    out["edge"] = [float(r["Boundary"][0].mean()) for r in (base, new)]
    out["grid"] = [float(r["Grid"][0].mean()) for r in (base, new)]
    diff = [np.abs(U.load_coupon(data, c)[0] - maps[c]).max() for c in U.TEST]
    return dict(out, largest_cell_change=dict(zip(U.TEST, map(float, diff))))


def redraw(data, draws=40):
    """How much does the headline gain move if the random windows are drawn again?"""
    v = []
    for seed in range(1000, 1000 + draws):
        r = score(data, seed)
        v.append(gain(r["Boundary"][0].mean(1), r["Grid"][0].mean(1)))
    m = np.array([x["mean"] for x in v])
    return dict(
        draws=draws,
        mean=float(m.mean()),
        low=float(m.min()),
        high=float(m.max()),
        all_six_win=int(sum(x["wins"] == 6 for x in v)),
    )


def serpentine(n):
    """Grid visited row by row, alternating direction."""
    p = U.xy[U.grid_ids(n)]
    rows = [p[p[:, 0] == r] for r in np.unique(p[:, 0])]
    return np.concatenate([r[:: 1 if i % 2 == 0 else -1] for i, r in enumerate(rows)])


def travel(data):
    """Straight-line probe travel in mm (2 mm cells), and overlap, at three budgets."""
    e, y, o, who = U.panels(data, U.TEST, 40, 23)
    dirty = np.array([m != "Clean" for _, m in who])
    length = lambda p: 2 * np.linalg.norm(np.diff(p, axis=-2), axis=-1).sum(-1)
    saved = load("ultrasound")["strategies"]
    out = {}
    for n in (12, 24, 48):
        # All windows, clean ones too: the random tie-breaks depend on the batch that was scored.
        path = U.run(e, o, "Boundary", S["Boundary"], n)[dirty]
        out[n] = dict(
            edge_mm=float(length(U.xy[path]).mean()),
            grid_mm=float(length(serpentine(n))),
            edge_iou=float(np.mean(saved["Boundary"][str(n)]["iou"])),
            grid_iou=float(np.mean(saved["Grid"][str(n)]["iou"])),
        )
    return out


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c, w = (p + z * z / (2 * n)) / d, z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [float(c - w), float(c + w)]


def detection():
    """Hit rate of the three pretrained surface networks against defect size, on KolektorSDD2."""
    read = lambda f: list(csv.DictReader(open(f"results/{f}.csv")))
    size = [int(r["tp"]) + int(r["fn"]) for r in read("blind") if r["model"] == "unet"]
    flags = {r["name"]: r["choice"]["flag"] for r in load("benchmark")}
    hits = {}
    for r in read("benchmark"):
        i = int(r["image"])
        assert (r["defective"] == "1") == (size[i] > 0), "the two files list images differently"
        hits.setdefault(r["network"], {})[i] = float(r["score"]) >= flags[r["network"]]
    bad = np.array([i for i, s in enumerate(size) if s > 0])
    order = bad[np.argsort([size[i] for i in bad], kind="stable")]
    out = {"pixels": "defect area on the 160 x 400 grid", "networks": {}}
    groups = np.array_split(order, 4)
    out["size_ranges"] = [[size[g[0]], size[g[-1]]] for g in groups]
    for net in sorted(h for h in hits if h.startswith("pretrained")):
        k = [int(sum(hits[net][i] for i in g)) for g in groups]
        out["networks"][net] = [
            dict(found=a, of=len(g), interval=wilson(a, len(g))) for a, g in zip(k, groups)
        ]
        out["networks"][net + " missed"] = int(sum(not hits[net][i] for i in bad))
    return out


def main():
    data = np.load("data/usmaps.npz")
    iou = lambda v: [s["iou"] for s in v]
    us = load("ultrasound")["strategies"]
    panel = load("panel")["sites"]
    first = iou(v for k, v in panel.items() if k != "D6_D7")
    second = iou(v for v in load("structure")["sites"].values() if "iou" in v)
    pair = lambda v: gain([x["Boundary"] for x in v], [x["Grid"] for x in v])
    out = dict(
        exact_tests=dict(
            coupons=gain(
                np.mean(us["Boundary"]["24"]["iou"], 1), np.mean(us["Grid"]["24"]["iou"], 1)
            ),
            panel_first=pair(first),
            panel_second_look=pair(second),
        ),
        redraw=redraw(data),
        travel=travel(data),
        detection=detection(),
        calibration=calibration(data),
    )
    Path("results/review.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    strip(sys.argv[2]) if sys.argv[1:2] == ["strip"] else main()
