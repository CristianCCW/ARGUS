import numpy as np
from scipy.ndimage import median_filter, gaussian_filter, binary_fill_holes, binary_closing, label
from PIL import Image

c = np.load("work/ucsd/ctmax.npz")["c"].copy()
e = np.median(np.r_[c[:60], c[-60:]], 0)
b = np.median(e)
bad = np.flatnonzero(e > b + 3)
print("artifact columns", bad.min(), bad.max(), len(bad), "background", b)
print(bad)
lo = bad[bad > 400].min() - 6
hi = bad[bad < 500].max() + 7
print("band", lo, hi)
t = np.linspace(0, 1, hi - lo)[None]
L = c[:, lo - 20 : lo].mean(1, keepdims=True)
R = c[:, hi : hi + 20].mean(1, keepdims=True)
c[:, lo:hi] = L * (1 - t) + R * t
s = gaussian_filter(median_filter(c, 5), 5)
mm = 0.028
yy, xx = np.indices((21, 21)) - 10
disk = yy**2 + xx**2 <= 100
o = {}
for n, T in (("loose", 20.5), ("truth", 22.5), ("strict", 26)):
    m = binary_fill_holes(binary_closing(np.pad(s > T, 20), disk)[20:-20, 20:-20])
    l, k = label(m)
    for i, a in enumerate(np.bincount(l.ravel())[1:], 1):
        if a * mm * mm < 10:
            m[l == i] = 0
    y, x = np.where(m)
    o[n] = m
    print(
        n,
        T,
        "area",
        round(m.sum() * mm * mm),
        "mm2, extent",
        (x.min() * mm).round(1),
        (x.max() * mm).round(1),
        (y.min() * mm).round(1),
        (y.max() * mm).round(1),
        "share of edge pixels",
        np.r_[m[0], m[-1], m[:, 0], m[:, -1]].mean().round(3),
    )
np.savez_compressed("work/ucsd/ctmask.npz", **o)
v = np.repeat(np.clip(c * 5, 0, 255).astype("u1")[:, :, None], 3, 2)
for n, col in (("loose", (80, 160, 255)), ("truth", (255, 80, 140)), ("strict", (255, 200, 60))):
    m = o[n]
    ed = m ^ np.roll(m, 3, 0) | m ^ np.roll(m, 3, 1)
    v[ed] = col
Image.fromarray(v).save("work/ucsd/mask.png")
