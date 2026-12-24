import numpy as np
from scipy.ndimage import (
    zoom,
    binary_fill_holes,
    label,
    gaussian_filter,
    median_filter,
    map_coordinates,
)
from PIL import Image

P = 0.508
Q = np.load("work/ucsd/env.npy", mmap_mode="r").reshape(211, 311, 2048)
Q = np.array(Q[40:180, 60:250])
fr = median_filter(
    (Q[:, :, :700] > 4000).argmax(2), 5
)  # central area, away from the backing patches
ok = np.ones(fr.shape, bool)
ok[35:115, 50:125] = 0
y, x = np.indices(fr.shape)
X = np.c_[x[ok], y[ok], np.ones(ok.sum())]
t = Q[:, :, 930:1090].argmax(2) + 930
c = np.linalg.lstsq(X, t[ok], rcond=None)[0]
pred = c[0] * x + c[1] * y + c[2]
print("back wall plane residual, samples", np.abs(t[ok] - pred[ok]).max().round(1))
amp = np.take_along_axis(Q, (pred.round().astype(int)[:, :, None] + np.arange(-15, 16)), 2).max(2)
ref = np.median(amp[ok])
L = np.clip(1 - amp / ref, 0, 1)
np.save("work/ucsd/loss.npy", L)
print(
    "undamaged loss 99th pct",
    np.percentile(L[ok], 99).round(3),
    "raw damaged area mm2",
    ((L > 0.5).sum() * P * P).round(),
    "filled",
    (binary_fill_holes(L > 0.5).sum() * P * P).round(),
)
M = np.load("work/ucsd/ctmask.npz")["truth"].astype("f4")
U = zoom(L, P / 0.25, order=1)
U = binary_fill_holes(U > 0.5).astype(float)
best = []


def fit(mm, k, f):
    m = np.rot90(M, k)
    m = m[:, ::-1] if f else m
    m = zoom(gaussian_filter(m, 4), mm * 2 / 0.25, order=1) > 0.5
    s = [a + b for a, b in zip(U.shape, m.shape)]
    c = np.fft.irfft2(np.fft.rfft2(U, s) * np.conj(np.fft.rfft2(m, s)), s)
    i = np.unravel_index(c.argmax(), s)
    return c.max() / (U.sum() + m.sum() - c.max()), i, m


for k in range(4):
    for f in (0, 1):
        v = fit(0.014, k, f)
        best.append((v[0], k, f))
        print("turn", k * 90, "mirror", f, "IoU %.3f" % v[0])
_, k, f = max(best)
print("best", k, f)
print(
    "scale check",
    [
        (round(s * 1000, 1), round(float(fit(s, k, f)[0]), 3))
        for s in np.arange(0.012, 0.0201, 0.001)
    ],
)
np.savez("work/ucsd/align.npz", k=k, f=f)
_, (a, b), m = fit(0.014, k, f)
im = np.repeat((np.clip(1 - zoom(L, P / 0.25, order=1), 0, 1) * 255).astype("u1")[:, :, None], 3, 2)
e = m ^ np.roll(m, 1, 0) | m ^ np.roll(m, 1, 1)
yy, xx = np.where(e)
im[yy + a, xx + b] = (255, 60, 130)
print("CT rectangle in UT frame, mm", np.array([a, b, a + m.shape[0], b + m.shape[1]]) * 0.25)
Image.fromarray(
    im[max(0, a - 30) : a + m.shape[0] + 30, max(0, b - 30) : b + m.shape[1] + 30]
).resize(((m.shape[1] + 60) * 5, (m.shape[0] + 60) * 5), 0).save("work/ucsd/overlay.png")
