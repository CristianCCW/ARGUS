"""Frozen scan strategies on a stiffened panel. Protocol: protocols/PANEL_TEST.md

python src/panel.py maps Dataset_WP7_Cranfield.zip   waveforms -> data/panelmaps.npz
python src/panel.py test                             scores once -> results/panel.json
"""

import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_fill_holes, label, median_filter
from scipy.signal import hilbert

from ultrasound import KINDS, iou, mapped, resample, run
from xray import FROZEN, gap, table, windows

DEV = "D6_D7"


def lossmap(e):
    """frames x samples x beams envelope -> beams x frames loss against the median beam at the same scan position."""
    med = median_filter(np.median(e, 2), (3, 1))
    g = median_filter(med[:, 85:230].argmax(1) + 85, 5)
    amp = np.stack([e[i, max(0, g[i] - 10) : g[i] + 11].max(0) for i in range(len(e))])
    ref = np.median(amp, 1, keepdims=True)
    m = np.clip(1 - amp / ref, 0, 1).T
    m[:, ref[:, 0] < 0.35 * np.median(ref)] = 0
    return m


def one(a):
    """Decode one scan. Runs in its own process."""
    path, n = a
    s = zipfile.ZipFile(path).read(n).decode("latin1")
    p = re.split(r"#Frame,(\d+),of,(\d+)", s)[1:]
    k, b = map(int, re.search(r"#Spec,\w+,(\d+),FL,\s*(\d+)", s).groups())
    out = {}
    for i in range(0, len(p), 3):
        v = np.fromstring(
            ",".join(l.rstrip("\r") for l in p[i + 2].split("\n") if l.strip() and l[0] != "#"),
            sep=",",
            dtype="f4",
        )
        if v.size == k * b:
            out[int(p[i])] = v.reshape(k, b)
    v = np.stack([out[i] for i in sorted(out)])
    assert sorted(out) == list(range(1, len(out) + 1)), n  # only trailing lines are missing
    return n.split("/")[-1][:-4], lossmap(
        np.abs(hilbert(v - v.mean(1, keepdims=True), axis=1))
    ).astype("f4")


def maps(path):
    """Decode every scan in the archive."""
    from concurrent.futures import ProcessPoolExecutor

    ns = [n for n in zipfile.ZipFile(path).namelist() if n.endswith(".csv") and "REPAIR" not in n]
    with ProcessPoolExecutor(3) as e:
        d = dict(e.map(one, [(path, n) for n in ns]))
    np.savez_compressed("data/panelmaps.npz", **d)
    print(len(d), "scans")


def damage(m, cut):
    """m on a 0.5 mm grid."""
    a = binary_fill_holes(m > cut)
    l, n = label(a)
    for i in range(1, n + 1):
        r = l == i
        if r.sum() * 0.25 < 10 or r[:4].any() or r[-4:].any():
            a[r] = False
    return a


def shift(ref, m):
    """Slide a repeat scan onto the reference scan by correlation."""
    s = tuple(a + b for a, b in zip(ref.shape, m.shape))
    c = np.fft.irfft2(np.fft.rfft2(ref, s) * np.conj(np.fft.rfft2(m, s)), s)
    y, x = np.unravel_index(c.argmax(), s)
    y -= s[0] * (y >= ref.shape[0])
    x -= s[1] * (x >= ref.shape[1])
    out = np.zeros(ref.shape)
    yy, xx = np.indices(ref.shape)
    yy, xx = yy - y, xx - x
    ok = (yy >= 0) & (yy < m.shape[0]) & (xx >= 0) & (xx < m.shape[1])
    out[ok] = m[yy[ok], xx[ok]]
    return out, (int(y), int(x))


def grid(m, how):
    """2 mm cells. 'point' reads the center, 'share' the damaged fraction."""
    h, w = (m.shape[0] // 4, m.shape[1] // 4)
    m = m[: 4 * h, : 4 * w]
    return m[2::4, 2::4] if how == "point" else m.reshape(h, 4, w, 4).mean((1, 3))


def build():
    """Echo cells and three reference masks for every site."""
    d = np.load("data/panelmaps.npz")
    fine = {k: resample(d[k], 0.6) for k in d.files}
    out = {}
    note = {}
    for k in d.files:
        if k.startswith("2020-12-10"):
            continue
        name = re.search(r"AR_(D\d+(?:_D\d+)?)_M", k)[1]
        e = fine[k]
        if name == "D4":
            rep = [shift(e, fine[q]) for q in d.files if q.startswith("2020-12-10")]
            note["D4 shifts, half mm"] = [s for _, s in rep]
            y = [np.sum([damage(r, c) for r, _ in rep], 0) >= 2 for c in (0.5, 0.4, 0.6)]
        else:
            y = [damage(e, c) for c in (0.5, 0.4, 0.6)]
        out[name] = (
            grid(e, "point"),
            [grid(v.astype(float), "share") for v in y],
            float(y[0].sum() * 0.25),
        )
    return out, note


def test():
    """Score every strategy on the test sites once."""
    assert not Path("results/panel.json").exists(), "This panel has already been scored"
    for f, h in FROZEN.items():
        assert hashlib.sha256(Path(f).read_bytes()).hexdigest() == h, f
    S = json.loads(Path("results/ussettings.json").read_text())
    M = S["mapper"]
    sites, note = build()
    print(note)
    res = dict(note={k: str(v) for k, v in note.items()}, sites={}, skipped={})
    for name, (e, ys, mm2) in sorted(sites.items(), key=lambda x: int(re.search(r"\d+", x[0])[0])):
        try:
            assert mm2 > 0, "no damaged region found"
            E, Y, O, who = windows(
                {
                    name + "|echo": e,
                    **{name + "|" + k: y for k, y in zip(("truth", "loose", "strict"), ys)},
                },
                [name],
                40,
                31,
            )
        except AssertionError as x:
            res["skipped"][name] = str(x)
            print(name, "not mappable:", x)
            continue
        r = dict(
            area=mm2,
            complete=float(table(iou(E > 0.5, Y[0]), who, [name]).mean()),
            iou={},
            found={},
            loose={},
            strict={},
            budget={},
            clean=int(sum(m == "Clean" for _, m in who)),
        )
        for k in KINDS:
            for n in (12, 24, 48):
                p = run(E, O, k, S[k], n)
                m = mapped(E, p, M)
                t = [float(table(iou(m, y), who, [name]).mean()) for y in Y]
                r["budget"].setdefault(k, {})[n] = t[0]
                if n == 24:
                    r["iou"][k], r["loose"][k], r["strict"][k] = t
                    r["found"][k] = float(
                        table(
                            np.take_along_axis(Y[0], p, 1).any(1).astype(float), who, [name]
                        ).mean()
                    )
        res["sites"][name] = r
        print(
            f"{name:6s} {mm2:5.0f} mm2 complete {r['complete']:.2f} |",
            " ".join(f"{k} {v:.3f}" for k, v in r["iou"].items()),
            flush=True,
        )
    T = [s for s in res["sites"] if s != DEV]
    v = {k: np.array([res["sites"][s]["iou"][k] for s in T]) for k in KINDS}
    res["mean"] = {k: float(x.mean()) for k, x in v.items()}
    res["edge_minus"] = {k: gap(v["Boundary"], v[k]) for k in KINDS if k != "Boundary"}
    g = res["edge_minus"]["Grid"]
    res["holds"] = bool(
        g["wins"] == len(T) if len(T) <= 5 else g["ci"][0] > 0 and g["wins"] >= len(T) - 1
    )
    print("test sites", T, "mean", {k: round(x, 3) for k, x in res["mean"].items()})
    print("edge minus grid", g, "HOLDS UP" if res["holds"] else "DOES NOT HOLD UP")
    Path("results/panel.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    maps(sys.argv[2]) if sys.argv[1] == "maps" else test()
