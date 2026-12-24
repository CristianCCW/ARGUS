"""Sparse scan strategies on real impact damage. Protocol: protocols/ULTRASOUND_TEST.md

    python src/ultrasound.py maps Dataset_WP2_cranfield.zip   waveforms -> data/usmaps.npz
    python src/ultrasound.py develop                          choose settings on development coupons
    python src/ultrasound.py test                             score the test coupons once

Array names, shared by every scan module:
  E  echo reading of each cell, 0 (healthy) to 1 (no wall echo), panels x 256
  Y  true damage of each cell      O  simulated surface cue
  P  settings of one strategy      M  settings of the shared mapper
"""

import json
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_fill_holes, label, map_coordinates
from scipy.signal import hilbert

COUPONS = {
    "1.6mm 2.5J": ("200834_1.6mm_2.5J", "1.6_2.5J_T2"),
    "1.6mm 4J": ("202424_1.6mm_4J", "1.6_4J_T4"),
    "1.6mm 8JA": ("201135_1.6mm_8JA", "1.6_8JA_T1"),
    "1.6mm 8JB": ("205552_1.6mm_8JB", "1.6_8JB_T4"),
    "1.6mm 12J": ("204201_1.6mm_12J", "1.6_12J_T1"),
    "3.2mm 8JA": ("213907_3.2mm_8JA", "001_8JA_T2"),
    "3.2mm 8JB": ("215158_3.2mm_8JB", "001_8JB_T2"),
    "3.2mm 12J": ("221625 _3.2mm_12J", "001_12J_T2"),
    "3.2mm 20J": ("222103 _3.2mm_20J", "001_20J_T1"),
}
DEV = ["1.6mm 4J", "1.6mm 8JA", "3.2mm 8JA"]
TEST = [c for c in COUPONS if c not in DEV]
# Millimetres between beams, checked against damage size on the development coupons.
PITCH = {"new": 0.6, "old": 0.8}


def backwall(raw, thin, old):
    """Peak back-wall envelope at each position. raw is frames x samples x beams."""
    env = np.abs(hilbert(raw - raw.mean(1, keepdims=True), axis=1))
    med = np.median(env, (0, 2))
    front = int(med[: (130 if thin else 90) if old else 200].argmax())
    lo = front + (60 if thin and old else 100)
    back = lo + int(med[lo:].argmax())
    r = int(0.12 * (back - front)) + 8
    return env[:, back - r : back + r].max(1).T


def loss(b, old):
    """Beams x frames. Reference strip: 15 mm near one end, skipping the probe run-on of the wheel scan."""
    s = slice(20, 35) if old else slice(3, 18)
    return np.clip(1 - b / np.median(b[:, s]), 0, 1)


def read_csv(z, name):
    """Decode one waveform file to frames x samples x beams."""
    s = z.read(name).decode("latin1")
    n = int(re.search(r"#Frame,1,of,(\d+)", s)[1])
    k, b = map(int, re.search(r"#Spec,\w+,(\d+),FL,\s*(\d+)", s).groups())
    a = np.fromstring(
        ",".join(l.rstrip("\r") for l in s.split("\n") if l.strip() and l[0] != "#"),
        sep=",",
        dtype="f4",
    )
    return a.reshape(n, k, b)


def resample(m, pitch):
    """To 0.5 mm in both directions."""
    h, w = m.shape
    y = np.arange(0, (h - 1) * pitch + 1e-6, 0.5) / pitch
    x = np.arange(0, w - 1 + 1e-6, 0.5)
    return map_coordinates(m, np.meshgrid(y, x, indexing="ij"), order=1)


def reference(m):
    """Damaged regions of the 2018 scan, without holes or specks under 10 square mm."""
    a = binary_fill_holes(m > 0.5)
    l, n = label(a)
    for i in range(1, n + 1):
        if (l == i).sum() * 0.25 < 10:
            a[l == i] = False
    return a


def align(new, old):
    """Shift the 2018 map onto the 2020 map by FFT correlation. Returns old values on new's grid, NaN outside."""
    H = new.shape[0] + old.shape[0]
    W = new.shape[1] + old.shape[1]
    o = old.copy()
    o[:, :30] = 0
    o[:, -30:] = 0
    c = np.fft.irfft2(np.fft.rfft2(new, (H, W)) * np.conj(np.fft.rfft2(o, (H, W))), (H, W))
    dy, dx = np.unravel_index(c.argmax(), c.shape)
    dy -= H * (dy >= new.shape[0])
    dx -= W * (dx >= new.shape[1])
    out = np.full(new.shape, np.nan)
    y, x = np.indices(new.shape)
    yy, xx = y - dy, x - dx
    ok = (yy >= 0) & (yy < old.shape[0]) & (xx >= 0) & (xx < old.shape[1])
    out[ok] = old[yy[ok], xx[ok]]
    return out, (int(dy), int(dx))


def pair(b_new, b_old, pitch=0.8):
    """The 2020 map, and the 2018 map moved onto it."""
    n = resample(loss(b_new, False), PITCH["new"])
    o = resample(loss(b_old, True), pitch)
    a, s = align(n, o)
    r = np.nan_to_num(a)
    return n, r, s


def cells(m, how):
    """2 mm cells, 16 x 49. 'point' takes the reading at the cell centre, 'share' the damaged fraction."""
    m = (
        m[1:65]
        if m.shape[0] >= 65
        else np.pad(m, ((0, 65 - m.shape[0]), (0, 0)), mode="edge")[1:65]
    )
    w = m.shape[1] // 4
    return (
        m[2::4, 2::4][:, :w] if how == "point" else m[:, : 4 * w].reshape(16, 4, w, 4).mean((1, 3))
    )


def load_coupon(d, c):
    """Echo cells and true damage cells of one coupon."""
    n, r, _ = pair(d[c + "|new"], d[c + "|old"])
    return cells(n, "point"), cells(reference(r).astype(float), "share") >= 0.5


xy = np.indices((16, 16)).reshape(2, -1).T
D = np.linalg.norm(xy[:, None] - xy, axis=2)


def panels(d, coupons, count, seed):
    """Random 32 mm panels. Returns echo, truth, cue and labels."""
    rng = np.random.default_rng(seed)
    E = []
    Y = []
    O = []
    who = []
    for ci, c in enumerate(coupons):
        e, y = load_coupon(d, c)
        for mode in ["Aligned", "Hidden", "Misleading", "Clean"]:
            got = 0
            tries = 0
            while got < count:
                tries += 1
                assert tries < 20000, (c, mode)
                j = rng.integers(0, e.shape[1] - 15)
                roll = rng.integers(16)
                f = (slice(None, None, rng.choice([-1, 1])), slice(None, None, rng.choice([-1, 1])))
                a, b = [np.roll(v[:, j : j + 16], roll, 0)[f].ravel() for v in (e, y)]
                if (mode == "Clean" and (b.any() or (a > 0.5).any())) or (
                    mode != "Clean" and b.sum() < 3
                ):
                    continue
                ctr = (
                    xy[rng.choice(np.flatnonzero(b))] if mode != "Clean" else rng.uniform(2, 13, 2)
                )
                if mode != "Clean":
                    # Cue follows the damage itself, using the damaged cell nearest the damage mean on a wrapped panel.
                    p = xy[b]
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
    return np.array(E), np.array(Y), np.array(O), who


class GP:
    """One Gaussian process per panel, updated one reading at a time. Shares a kernel, allows several prior means."""

    def __init__(self, means, ell, sd=0.35, noise=0.05, steps=48):
        n = len(means[0])
        self.m = [v.astype("f4").copy() for v in means]
        self.K = (sd**2 * np.exp(-(D**2) / (2 * ell**2))).astype("f4")
        self.U = np.zeros((n, steps, 256), "f4")
        self.v = np.full((n, 256), sd**2, "f4")
        self.k = 0
        self.s2 = noise**2
        self.ll = np.zeros((n, len(means)))
        self.r = np.arange(n)

    def add(self, i, v):
        """Condition on reading v at cell i of each panel."""
        u = self.U[:, : self.k]
        c = self.K[i] - np.einsum("nk,nkj->nj", u[self.r, :, i], u)
        s = c[self.r, i] + self.s2
        for j, m in enumerate(self.m):
            e = v - m[self.r, i]
            self.ll[:, j] -= 0.5 * (e * e / s + np.log(s))
            m += c * (e / s)[:, None]
        w = c / np.sqrt(s)[:, None]
        self.U[:, self.k] = w
        self.k += 1
        self.v -= w * w

    def var(self):
        """Remaining variance of every cell."""
        return np.maximum(self.v, 1e-9)


def grid_ids(n):
    """A regular grid of 12, 24 or 48 cells."""
    r, c = {12: (3, 4), 24: (4, 6), 48: (6, 8)}[n]
    return [
        int((i + 0.5) * 16 / r) * 16 + int((j + 0.5) * 16 / c) for i in range(r) for j in range(c)
    ]


def run(E, O, kind, P, n=24, seed=0):
    """Probe order for every panel. Only readings at visited cells are ever used."""
    N = len(E)
    R = np.arange(N)
    rng = np.random.default_rng(seed)
    jit = rng.random((N, 256)) * 1e-4
    path = np.zeros((N, n), int)
    if kind == "Grid":
        return np.repeat(np.array(grid_ids(n))[None], N, 0)
    gap = np.full((N, 256), 25.0)
    near = np.zeros((N, 256))
    seen = np.zeros((N, 256), bool)
    cue = np.clip(O - 0.1, 0, 1)
    if kind in ("Bayesian", "Boundary", "Trust"):
        g = GP([np.zeros((N, 256))] + ([P["a"] * cue] if kind == "Trust" else []), P["ell"])
    for k in range(n):
        if kind == "Coverage":
            s = gap.copy()
        elif kind == "Camera":
            s = np.minimum(gap, 4) + 6 * O
        elif kind == "Original":
            s = gap.copy() if k % 3 == 1 else np.minimum(gap, 3) + 2 * O + 6 * near
        else:
            v = g.var()
            m = g.m[0]
            if kind == "Trust":
                w = 1 / (1 + np.exp(np.clip(g.ll[:, 0] - g.ll[:, 1], -50, 50)))[:, None]
                m = w * g.m[1] + (1 - w) * g.m[0]
                v = v + w * (1 - w) * (g.m[1] - g.m[0]) ** 2
            q = np.sqrt(v)
            s = (
                m + P["k"] * q
                if kind == "Bayesian" or P.get("rule") == "seek"
                else P["k"] * q - np.abs(m - P["cut"])
            ) + 0.01 * np.minimum(gap, 8)
        s = s + jit
        s[seen] = -np.inf
        i = s.argmax(1)
        path[:, k] = i
        v_ = E[R, i]
        seen[R, i] = True
        gap = np.minimum(gap, D[i])
        near = np.maximum(near, np.where((v_ > 0.58)[:, None], np.exp(-D[i] ** 2 / 6), 0))
        if kind in ("Bayesian", "Boundary", "Trust"):
            g.add(i, v_.astype("f4"))
    return path


def mapped(E, path, M):
    """Damage map from the visited cells. Every strategy shares this mapper."""
    g = GP([np.zeros(E.shape)], M["ell"])
    R = np.arange(len(E))
    for k in range(path.shape[1]):
        g.add(path[:, k], E[R, path[:, k]].astype("f4"))
    return g.m[0] >= M["cut"]


def iou(p, y):
    """Overlap of each predicted mask with the truth."""
    return (p & y).sum(1) / np.maximum(1, (p | y).sum(1))


def group(v, who, coupons, modes=("Aligned", "Hidden", "Misleading")):
    """Average panel scores into a coupon x cue table."""
    w = np.array([a + "|" + b for a, b in who])
    return np.array([[v[w == c + "|" + m].mean() for m in modes] for c in coupons])


KINDS = ["Grid", "Coverage", "Camera", "Original", "Bayesian", "Boundary", "Trust"]


def one(a):
    """Decode one scan. Runs in its own process."""
    path, c, which = a
    z = zipfile.ZipFile(path)
    tag = COUPONS[c][which == "old"]
    name = next(n for n in z.namelist() if n.endswith(".csv") and tag in n)
    return c + "|" + which, backwall(read_csv(z, name), c[:3] == "1.6", which == "old").astype("f4")


def maps(path):
    """Decode both scans of every coupon."""
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(2) as e:
        d = dict(e.map(one, [(path, c, w) for c in COUPONS for w in ("new", "old")]))
    np.savez_compressed("data/usmaps.npz", **d)
    print(len(d), "back-wall maps")


def check():
    """Correlation of the two scans at several assumed probe spacings."""
    d = np.load("data/usmaps.npz")
    for p in (0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 1):
        print(
            "wheel pitch",
            p,
            [
                round(float(np.corrcoef(n.ravel(), r.ravel())[0, 1]), 3)
                for n, r, _ in (pair(d[c + "|new"], d[c + "|old"], p) for c in DEV)
            ],
        )


def evaluate(E, Y, O, who, kind, P, M, coupons, n=24):
    """IoU and share of panels with a hit, for one strategy."""
    path = run(E, O, kind, P, n)
    hit = np.take_along_axis(Y, path, 1).any(1)
    return (
        group(iou(mapped(E, path, M), Y), who, coupons),
        group(hit.astype(float), who, coupons),
        path,
    )


def develop():
    """Choose the mapper and every strategy on the development coupons."""
    d = np.load("data/usmaps.npz")
    E, Y, O, who = panels(d, DEV, 40, 11)
    dam = np.array([m != "Clean" for _, m in who])
    E, Y, O = E[dam], Y[dam], O[dam]
    who = [w for w in who if w[1] != "Clean"]
    best = max(
        (
            (
                group(iou(mapped(E, run(E, O, "Grid", {}), dict(ell=l, cut=c)), Y), who, DEV).mean()
                + group(
                    iou(mapped(E, run(E, O, "Coverage", {}), dict(ell=l, cut=c)), Y), who, DEV
                ).mean()
            )
            / 2,
            l,
            c,
        )
        for l in (1.5, 2, 2.5, 3, 3.5, 4, 5)
        for c in (0.3, 0.4, 0.5, 0.6, 0.7)
    )
    M = dict(ell=best[1], cut=best[2])
    print("mapper", M, round(best[0], 3), flush=True)
    out = dict(mapper=M)
    for kind in KINDS:
        if kind in ("Grid", "Coverage", "Camera", "Original"):
            opts = [{}]
        elif kind == "Trust":
            opts = [
                dict(ell=l, k=k, cut=M["cut"], a=a, rule=r)
                for l in (2, 3, 4)
                for a in (0.3, 0.5, 0.8)
                for r, ks in (("seek", (1, 3, 6)), ("edge", (1, 2, 3, 5)))
                for k in ks
            ]
        else:
            opts = [
                dict(ell=l, k=k, cut=M["cut"])
                for l in (1.5, 2, 3, 4, 5)
                for k in ((0.5, 1, 2, 3, 5, 8) if kind == "Bayesian" else (1, 2, 3, 5))
            ]
        r = [(evaluate(E, Y, O, who, kind, P, M, DEV)[0].mean(), i) for i, P in enumerate(opts)]
        v, i = max(r)
        out[kind] = opts[i]
        print(kind, round(v, 3), opts[i], flush=True)
    Path("results/ussettings.json").write_text(json.dumps(out, indent=1))


def test():
    """Score every strategy on the test coupons once."""
    assert not Path("results/ultrasound.json").exists(), "Test coupons have already been scored"
    d = np.load("data/usmaps.npz")
    S = json.loads(Path("results/ussettings.json").read_text())
    M = S["mapper"]
    E, Y, O, who = panels(d, TEST, 40, 23)
    res = dict(coupons=TEST, settings=S, strategies={})
    dam = np.array([m != "Clean" for _, m in who])  # noqa: F841, kept to match the locked file
    modes = np.array([m for _, m in who])
    ceil = iou(E > 0.5, Y)
    res["ceiling"] = group(ceil, who, TEST).mean(1).tolist()
    print("complete 2020 scan", np.round(res["ceiling"], 3))
    for kind in KINDS:
        r = dict()
        for n in (12, 24, 48):
            a, h, path = evaluate(E, Y, O, who, kind, S[kind], M, TEST, n)
            r[n] = dict(iou=a.tolist(), hit=h.tolist())
            if n == 24:
                r["clean_alarm"] = float(mapped(E, path, M)[modes == "Clean"].any(1).mean())
        res["strategies"][kind] = r
        print(
            f"{kind:9s}",
            "IoU by cue",
            np.round(np.mean(r[24]["iou"], 0), 3),
            "mean",
            round(float(np.mean(r[24]["iou"])), 3),
            "| found",
            np.round(np.mean(r[24]["hit"], 0), 3),
            "| clean alarm",
            round(r["clean_alarm"], 3),
            flush=True,
        )
    T = np.array(res["strategies"]["Trust"][24]["iou"]).mean(1)
    idx = np.random.default_rng(5).integers(0, len(TEST), (5000, len(TEST)))
    res["compare"] = {}
    for k in KINDS[:-1]:
        q = T - np.array(res["strategies"][k][24]["iou"]).mean(1)
        res["compare"][k] = [
            float(q.mean()),
            *np.percentile(q[idx].mean(1), [2.5, 97.5]).tolist(),
            int((q > 0).sum()),
        ]
        print("Trust minus", k, np.round(res["compare"][k], 3))
    Path("results/ultrasound.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    dict(maps=lambda: maps(sys.argv[2]), check=check, develop=develop, test=test)[sys.argv[1]]()
