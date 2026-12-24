"""Seeded damage: known shapes added to real scans, to compare the two back-wall readings.

Protocol: protocols/STRUCTURE_TEST.md. Used by structest.py.
"""

import warnings

warnings.filterwarnings("ignore")
import numpy as np
from scipy.ndimage import binary_dilation, gaussian_filter, label

import structure as S
from panel import damage, lossmap
from ultrasound import resample


def mapit(e, new, **k):
    """Damage mask of a scan, with the first or the new reading."""
    m = S.reading(e, **k) if new else lossmap(e)
    return damage(resample(np.nan_to_num(m), 0.6), 0.5)


def largest(a):
    """Keep only the largest region."""
    l, n = label(a)
    return l == 1 + np.bincount(l.ravel())[1:].argmax() if n else a


def plant(e, rng, kind, g, ok, skin, flange, avoid):
    """Add one ellipse. Returns the changed scan and the true shape on the 0.5 mm map, or None."""
    n, T, b = e.shape
    step = np.flatnonzero((np.abs(np.diff(g)) > 25) | (np.diff(ok.astype(int)) != 0)) + 0.5
    far = np.array([np.abs(step - f).min() if len(step) else 99 for f in range(n)])
    pool = np.flatnonzero(
        ok
        & (
            (far <= 4)
            if kind == "edge"
            else (far > 10) if kind == "open" else (np.abs(g - flange) < 12) & (far > 4)
        )
    )
    pool = pool[(pool > 16) & (pool < n - 17)]
    if not len(pool):
        return None
    for _ in range(60):
        f0 = rng.choice(pool)
        b0 = rng.uniform(16, b - 17)
        a = rng.uniform(3.5, 8, 2)
        t = rng.uniform(0, np.pi)
        f, bb = np.meshgrid(np.arange(n) - f0, (np.arange(b) - b0) * 0.6, indexing="ij")
        m = ((f * np.cos(t) + bb * np.sin(t)) / a[0]) ** 2 + (
            (bb * np.cos(t) - f * np.sin(t)) / a[1]
        ) ** 2 <= 1
        y = resample(m.T.astype(float), 0.6) > 0.5
        if not (binary_dilation(y, iterations=6) & avoid).any():
            break
    else:
        return None
    w = gaussian_filter(m.astype(float), 0.7)
    out = e.copy()
    z = np.arange(T)
    R = np.median(e[ok][:, S.SET["lo"] : S.SET["hi"]].max(1))
    if kind == "disbond":
        # The flange has peeled off, so the skin wall comes back instead.
        d, amp = skin, rng.uniform(0.6, 0.95)
    else:
        d, amp = rng.uniform(100, skin - 22), rng.uniform(0.2, 0.6)
    out *= 1 - 0.9 * w[:, None, :] * (z > d + 8)[None, :, None]
    return out + (R * amp * w)[:, None, :] * np.exp(-(((z - d) / 5) ** 2) / 2)[None, :, None], y


def trial(e, seed, kinds=("edge", "open", "disbond"), configs=({},)):
    """One row per seed and reading: kind, reading, IoU, share found, false area in mm2, all within 32 mm of the seed."""
    g, _, ok = S.track(S.shear(e, S.slant(e, S.SET)), S.SET)
    k = g[ok]
    skin = float(np.median(k[k < 200])) if (k < 200).any() else 165.0
    flange = float(np.median(k[k >= 200])) if (k >= 200).any() else -99
    base = [mapit(e, False)] + [mapit(e, True, **c) for c in configs]
    real = np.any([largest(b) for b in base], 0)
    real = binary_dilation(real, iterations=4)
    rng = np.random.default_rng(seed)
    rows = []
    for kind in kinds:
        p = plant(e, rng, kind, g, ok, skin, flange, real)
        if p is None:
            continue
        s, y = p
        cy, cx = [int(v.mean()) for v in np.where(y)]
        w = (slice(max(0, cy - 32), cy + 32), slice(max(0, cx - 32), cx + 32))
        keep = ~real[w]
        t = y[w] & keep
        for i, m in enumerate([mapit(s, False)] + [mapit(s, True, **c) for c in configs]):
            m = m[w] & keep
            rows.append(
                (
                    kind,
                    i,
                    float((m & t).sum() / max(1, (m | t).sum())),
                    float((m & t).sum() / t.sum()),
                    float((m & ~t).sum() * 0.25),
                )
            )
    return rows
