"""A back-wall reading that knows about stiffener edges. Protocol: protocols/STRUCTURE_TEST.md

The first reading (panel.py) searched samples 85 to 230 for the wall. Beside a flange no wall
comes back, so it locked onto ringing from the front surface and compared noise with noise.
"""

import numpy as np
from scipy.ndimage import median_filter

# Wall search range in samples, gate half width, and the weakest wall still worth reading.
SET = dict(lo=130, hi=265, half=10, weak=0.27)


def shear(a, slope, back=False):
    """Slide each beam along the scan so that a slanted stiffener edge becomes straight. a is frames x ... x beams."""
    n, b = a.shape[0], a.shape[-1]
    s = np.round((np.arange(b) - (b - 1) / 2) * slope).astype(int) * (-1 if back else 1)
    o = np.empty_like(a)
    for k in range(b):
        o[..., k] = a[np.clip(np.arange(n) + s[k], 0, n - 1), ..., k]
    return o


def track(q, P):
    """Depth and strength of the wall at each line of the scan, from the median beam."""
    m = median_filter(np.median(q, 2), (3, 1))[:, P["lo"] : P["hi"]]
    g = median_filter(m.argmax(1), 5) + P["lo"]
    h = P["half"]
    r = np.array([np.median(q[f, g[f] - h : g[f] + h + 1].max(0)) for f in range(len(q))])
    good = np.median(r[r > 0.5 * np.median(r)])
    return g, r, (r >= P["weak"] * good) & (g > P["lo"] + 3)


def slant(e, P):
    """Slope, in lines per beam, at which the wall depth agrees best from beam to beam."""
    w = median_filter(e[:, P["lo"] : P["hi"]].argmax(1).astype(float), (3, 3))
    t = np.arange(-0.4, 0.41, 0.05)
    c = []
    for s in t:
        q = shear(w, s)[12:-12]
        c.append(np.abs(q - np.median(q, 1, keepdims=True)).clip(0, 30).mean())
    c = np.array(c)
    z = len(t) // 2
    i = int(c.argmin())
    return float(t[i]) if c[i] < 0.93 * c[z] else 0.0


def reading(e, info=False, **kw):
    """Envelope, frames x samples x beams -> loss map, beams x frames (NaN where no wall can be read)."""
    P = {**SET, **kw}
    h = P["half"]
    s = slant(e, P)
    q = shear(e, s)
    n = len(q)
    g, r, ok = track(q, P)
    amp = np.full((n, q.shape[2]), np.nan)
    for f in np.flatnonzero(ok):
        amp[f] = q[f, g[f] - h : g[f] + h + 1].max(0) / r[f]
    amp /= np.nanmedian(amp, 1, keepdims=True).clip(0.5)
    amp /= np.clip(np.nanmedian(amp, 0), 0.6, 1.4)
    loss = shear(np.clip(1 - amp, 0, 1), s, True).T.astype("f4")
    return (loss, dict(slant=s, gate=g, ok=ok)) if info else loss
