"""Compare the two back-wall readings on the stiffened panel. Protocol: protocols/STRUCTURE_TEST.md

python src/structest.py Dataset_WP7_Cranfield.zip   scores once -> results/structure.json
"""

import json
import re
import sys
import warnings
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import hilbert

import seed
import structure
from panel import damage, grid, lossmap, shift
from ultrasound import KINDS, iou, mapped, resample, run
from xray import gap, table, windows

SITES = ["D2", "D3", "D4", "D8", "D9", "D11", "D12", "D13"]
DRAWS = 12
warnings.filterwarnings("ignore")


def envelope(path, n):
    """Decode one scan to its echo envelope, frames x samples x beams."""
    s = zipfile.ZipFile(path).read(n).decode("latin1")
    p = re.split(r"#Frame,(\d+),of,(\d+)", s)[1:]
    k, b = map(int, re.search(r"#Spec,\w+,(\d+),FL,\s*(\d+)", s).groups())
    o = {}
    for i in range(0, len(p), 3):
        v = np.fromstring(
            ",".join(l.rstrip("\r") for l in p[i + 2].split("\n") if l.strip() and l[0] != "#"),
            sep=",",
            dtype="f4",
        )
        if v.size == k * b:
            o[int(p[i])] = v.reshape(k, b)
    v = np.stack([o[i] for i in sorted(o)])
    return np.abs(hilbert(v - v.mean(1, keepdims=True), axis=1)).astype("f4")


def job(a):
    """Read one scan both ways and plant damage in it. Runs in its own process."""
    path, name, n = a
    e = envelope(path, n)
    new = structure.reading(e)
    rows = []
    if name in SITES:
        for i in range(DRAWS):
            rows += [(name,) + r for r in seed.trial(e, 1000 + i)]
    return name, lossmap(e).astype("f4"), new, rows


def main(path):
    """Seeded damage, repeat scans, then the scan strategies on the new maps."""
    assert not Path("results/structure.json").exists(), "This comparison has already been scored"
    J = []
    for n in zipfile.ZipFile(path).namelist():
        m = re.search(r"AR_(D\d+(?:_D\d+)?)_M", n)
        if n.endswith(".csv") and (m or "2020-12-10" in n):
            J.append((path, m[1] if m else "D4 repeat " + re.search(r"D4_(\w+)", n)[1], n))
    with ProcessPoolExecutor(3) as e:
        R = list(e.map(job, J))
    np.savez_compressed(
        "data/structmaps.npz",
        **{f"{n}|{k}": v for n, o, w, _ in R for k, v in (("old", o), ("new", w))},
    )
    rows = sum((r[3] for r in R), [])
    res = dict(settings=structure.SET, seeds={}, sites={})
    for kind in ("edge", "open", "disbond"):
        v = {
            i: np.array(
                [
                    np.mean(
                        [
                            [r[3], r[4], r[5]]
                            for r in rows
                            if r[0] == s and r[1] == kind and r[2] == i
                        ]
                        or [[np.nan] * 3],
                        0,
                    )
                    for s in SITES
                ]
            )
            for i in (0, 1)
        }
        ok = np.isfinite(v[0][:, 0])
        res["seeds"][kind] = dict(
            count=sum(r[1] == kind and r[2] == 0 for r in rows),
            old=np.nanmean(v[0], 0).tolist(),
            new=np.nanmean(v[1], 0).tolist(),
            per_site={
                s: [float(v[0][i, 0]), float(v[1][i, 0])] for i, s in enumerate(SITES) if ok[i]
            },
            gain=gap(v[1][ok, 0], v[0][ok, 0]),
        )
        print(kind, {k: x for k, x in res["seeds"][kind].items()})
    g = res["seeds"]["edge"]["gain"]
    res["works"] = bool(
        g["ci"][0] > 0 and g["wins"] >= 7 and res["seeds"]["open"]["gain"]["mean"] >= -0.05
    )
    print("THE FIX WORKS" if res["works"] else "THE FIX IS NOT CONFIRMED")
    F = {
        (n, k): resample(np.nan_to_num(m), 0.6)
        for n, o, w, _ in R
        for k, m in (("old", o), ("new", w))
    }
    un = {n: float(np.isnan(w).mean()) for n, _, w, _ in R}
    rep = [n for n, *_ in R if "repeat" in n]
    d = {}
    agree = {}
    for k in ("old", "new"):
        A = [F["D4", k]] + [shift(F["D4", k], F[n, k])[0] for n in rep]
        Q = [damage(a, 0.5) for a in A]
        agree[k] = [
            float((Q[i] & Q[j]).sum() / max(1, (Q[i] | Q[j]).sum()))
            for i in range(4)
            for j in range(i)
        ]
        if k == "new":
            for s in SITES:
                e = F[s, k]
                ys = (
                    [np.sum([damage(a, c) for a in A[1:]], 0) >= 2 for c in (0.5, 0.4, 0.6)]
                    if s == "D4"
                    else [damage(e, c) for c in (0.5, 0.4, 0.6)]
                )
                d[s + "|echo"] = grid(e, "point")
                for q, y in zip(("truth", "loose", "strict"), ys):
                    d[s + "|" + q] = grid(y.astype(float), "share")
                res["sites"][s] = dict(area=float(ys[0].sum() * 0.25), unreadable=un[s])
    for s in SITES:
        res["sites"][s]["old_area"] = float(damage(F[s, "old"], 0.5).sum() * 0.25)
        print(s, res["sites"][s])
    res["agreement"] = {k: dict(mean=float(np.mean(v)), pairs=v) for k, v in agree.items()}
    print("D4 agreement", res["agreement"])
    S = json.loads(Path("results/ussettings.json").read_text())
    M = S["mapper"]
    T = []
    I = []
    for s in SITES:
        try:
            assert res["sites"][s]["area"] > 0, "no damaged region found"
            E, Y, O, who = windows(d, [s], 40, 31)
        except AssertionError as x:
            res["sites"][s]["skipped"] = str(x)
            print(s, "not mappable:", x)
            continue
        v = {
            k: float(table(iou(mapped(E, run(E, O, k, S[k], 24), M), Y[0]), who, [s]).mean())
            for k in KINDS
        }
        res["sites"][s].update(iou=v, complete=float(table(iou(E > 0.5, Y[0]), who, [s]).mean()))
        T.append(s)
        I.append(v)
        print(s, {k: round(x, 3) for k, x in v.items()}, flush=True)
    res["strategies"] = dict(
        sites=T,
        mean={k: float(np.mean([v[k] for v in I])) for k in KINDS},
        edge_minus_grid=gap(np.array([v["Boundary"] for v in I]), np.array([v["Grid"] for v in I])),
    )
    print(res["strategies"])
    Path("results/structure.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
