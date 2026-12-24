"""Score the frozen scan strategies against X-ray CT. Protocol: protocols/XRAY_TEST.md

    python src/xray.py score xraymaps.npz      writes results/xray.json, once

xraymaps.npz holds 2 mm cell maps per panel, NaN where a scan has no coverage:
'NAME|echo' back-wall loss 0-1, and 'NAME|truth', 'NAME|loose', 'NAME|strict' damaged share 0-1.

Array names, shared by every scan module:
  E  echo reading of each cell, 0 (healthy) to 1 (no wall echo), panels x 256
  Y  true damage of each cell      O  simulated surface cue
  P  settings of one strategy      M  settings of the shared mapper
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from ultrasound import KINDS, iou, mapped, run, xy

FROZEN = {
    "protocols/locked/ultrasound.py": "75e770ab83751227633521579e611c9334daa61f244dde795391c874ecd3bb33",
    "results/ussettings.json": "76080e16076eb569503e4c62666926de11611599e79b903a18bce84db3521116",
}
CUES = ("Aligned", "Hidden", "Misleading")


def windows(d, names, count, seed):
    """Random windows. Returns readings, three versions of the truth, cues and labels."""
    rng = np.random.default_rng(seed)
    E = []
    Y = []
    O = []
    who = []
    for c in names:
        e = d[c + "|echo"]
        ys = [d[c + "|" + k] for k in ("truth", "loose", "strict")]
        h, w = e.shape
        assert h >= 16 and w >= 16, (c, e.shape)
        for mode in CUES + ("Clean",):
            got = 0
            for _ in range(20000):
                if got == count:
                    break
                i, j = rng.integers(h - 15), rng.integers(w - 15)
                f = (slice(None, None, rng.choice([-1, 1])), slice(None, None, rng.choice([-1, 1])))
                a, *b = [v[i : i + 16, j : j + 16][f].ravel() for v in (e, *ys)]
                if any(np.isnan(v).any() for v in (a, *b)):
                    continue
                b = np.array([v >= 0.5 for v in b])
                n = b[0].sum()
                if (mode == "Clean" and (b.any() or (a > 0.5).any())) or (
                    mode != "Clean" and not 3 <= n <= 230
                ):
                    continue
                ctr = rng.uniform(2, 13, 2)
                if mode != "Clean":
                    p = xy[b[0]]
                    ctr = p[np.abs(p - np.median(p, 0)).sum(1).argmin()]
                if mode == "Aligned":
                    ctr = ctr + rng.normal(0, 0.9, 2)
                if mode == "Misleading":
                    ctr = np.where(ctr > 7.5, 3, 12)
                o = np.exp(-((xy - ctr) ** 2).sum(1) / 10) * (mode != "Hidden")
                E.append(a)
                Y.append(b)
                O.append(np.clip(o + rng.normal(0.1, 0.13, 256), 0, 1))
                who.append((c, mode))
                got += 1
            assert got == count or mode == "Clean", (c, mode, got)
    return np.array(E), np.array(Y).transpose(1, 0, 2), np.array(O), who


def table(v, who, names):
    """Average window scores into a panel x cue table."""
    w = np.array(["|".join(x) for x in who])
    return np.array([[v[w == c + "|" + m].mean() for m in CUES] for c in names])


def gap(a, b):
    """Mean paired difference, with an interval that resamples panels."""
    q = a - b
    i = np.random.default_rng(5).integers(0, len(q), (5000, len(q)))
    return dict(
        mean=float(q.mean()),
        ci=np.percentile(q[i].mean(1), [2.5, 97.5]).tolist(),
        wins=int((q > 0).sum()),
        panels=len(q),
    )


def score(file, out="results/xray.json"):
    """Check the frozen files, then score every strategy once."""
    assert not Path(out).exists(), "These panels have already been scored"
    here = Path(__file__).parents[1]
    for f, h in FROZEN.items():
        assert hashlib.sha256((here / f).read_bytes()).hexdigest() == h, (
            f + " changed after the protocol was locked"
        )
    S = json.loads((here / "results/ussettings.json").read_text())
    M = S["mapper"]
    d = np.load(file)
    names = sorted({k.split("|")[0] for k in d.files})
    E, Y, O, who = windows(d, names, 40, 31)
    clean = np.array([m == "Clean" for _, m in who])
    res = dict(panels=names, clean_windows=int(clean.sum()), strategies={})
    res["complete_scan"] = table(iou(E > 0.5, Y[0]), who, names).mean(1).tolist()
    print(len(names), "panels, complete ultrasound scan vs CT", np.round(res["complete_scan"], 3))
    P = {}
    for k in KINDS:
        r = {}
        for n in (12, 24, 48):
            path = run(E, O, k, S[k], n)
            m = mapped(E, path, M)
            t = [table(iou(m, y), who, names) for y in Y]
            hit = np.take_along_axis(Y[0], path, 1).any(1).astype(float)
            r[n] = dict(
                iou=t[0].tolist(),
                loose=float(t[1].mean()),
                strict=float(t[2].mean()),
                found=float(table(hit, who, names).mean()),
            )
            if n == 24:
                P[k] = t[0].mean(1)
                r["clean_alarm"] = float(m[clean].any(1).mean()) if clean.any() else None
        res["strategies"][k] = r
        print(
            f"{k:9s} IoU {P[k].mean():.3f}  per panel {np.round(P[k],2)}  loose {r[24]['loose']:.3f} strict {r[24]['strict']:.3f}  found {r[24]['found']:.3f}"
        )
    res["edge_minus"] = {k: gap(P["Boundary"], P[k]) for k in KINDS if k != "Boundary"}
    g = res["edge_minus"]["Grid"]
    need = len(names) - 1
    res["confirmed"] = bool(g["ci"][0] > 0 and g["wins"] >= need)
    print(
        "PRIMARY edge search minus grid",
        {k: np.round(v, 3).tolist() for k, v in g.items()},
        "CONFIRMED" if res["confirmed"] else "NOT CONFIRMED",
    )
    Path(out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__" and sys.argv[1:2] == ["score"]:
    score(sys.argv[2])
