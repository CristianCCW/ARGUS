import numpy as np
from scipy.ndimage import zoom, gaussian_filter, median_filter, uniform_filter1d, map_coordinates
from PIL import Image

P = 0.508
V = np.load("work/ucsd/ct.npy", mmap_mode="r")
n, h, w = V.shape
C = np.load("work/ucsd/ctmax.npz")
top, bot = C["top"], C["bot"]
# CT: depth from the impact (glass) side of the nearest crack, 0-1, on 8 px coarse grid
H, W = h // 4, w // 4
first = np.full((H, W), np.nan)
for a in range(0, H * 4, 96):
    lo, hi = max(0, a - 4), min(h, a + 100)
    v = gaussian_filter(np.array(V[:, lo:hi]).astype("f4"), (0.8, 2, 2))
    c = uniform_filter1d(v, 31, 0) - v
    z = np.arange(n)[:, None, None]
    c[(z < top[None, lo:hi] + 12) | (z > bot[None, lo:hi] - 30)] = 0
    k = slice(a - lo, a - lo + min(96, H * 4 - a))
    c = c[:, k, : W * 4][:, ::4, ::4] > 26
    f = n - 1 - c[::-1].argmax(0)
    f = np.where(
        c.any(0),
        (bot[a : a + c.shape[1] * 4 : 4, : W * 4 : 4] - f)
        / (bot - top)[a : a + c.shape[1] * 4 : 4, : W * 4 : 4],
        np.nan,
    )
    first[a // 4 : a // 4 + f.shape[0]] = f
M = np.load("work/ucsd/ctmask.npz")["strict"][: H * 4 : 4, : W * 4 : 4]
first[~M] = np.nan
# UT: time of first strong internal echo, 0-1 between front and back wall
Q = np.array(np.load("work/ucsd/env.npy", mmap_mode="r").reshape(211, 311, 2048)[40:180, 60:250])
fr = median_filter((Q[:, :, :700] > 4000).argmax(2), 3)
T = 560 + 65
e = np.stack([np.take_along_axis(Q, (fr + k)[:, :, None], 2)[:, :, 0] for k in range(0, 700)], 2)
L = np.load("work/ucsd/loss.npy")
ok = L < 0.1
base = np.percentile(e[ok], 99, axis=0)
bw = int(np.median(e[ok], 0)[450:].argmax() + 450)
g = e[:, :, 110 : bw - 40] > 1.6 * base[None, None, 110 : bw - 40]
tof = np.where(g.any(2), (g.argmax(2) + 110) / bw, np.nan)
tof[L < 0.5] = np.nan
print(
    "back wall", bw, "samples after front; echo found in", np.isfinite(tof[L > 0.5]).mean().round(2)
)
np.savez("work/ucsd/depths.npz", first=first, tof=tof)
# dent: surface height maps
frf = (Q[:, :, :700] > 4000).argmax(2).astype(float)
y, x = np.indices(frf.shape)
X = np.c_[x[ok], y[ok], np.ones(ok.sum())]
d = median_filter(
    frf
    - (
        np.c_[x.ravel(), y.ravel(), np.ones(x.size)] @ np.linalg.lstsq(X, frf[ok], rcond=None)[0]
    ).reshape(x.shape),
    3,
)


def width(m, px):
    m = gaussian_filter(m, 1.0)
    cy, cx = np.unravel_index(m.argmax(), m.shape)
    r = np.hypot(*(np.indices(m.shape) - np.array([cy, cx])[:, None, None]))
    o = []
    pr = np.array([m[(r >= q) & (r < q + 1)].mean() for q in range(int(min(m.shape) / 2.2))])
    return (
        (cy, cx),
        [
            round(
                float(
                    np.interp(
                        -f, -pr[: pr.argmin() + 1] / pr.max(), np.arange(pr.argmin() + 1) + 0.5
                    )
                    * px
                ),
                2,
            )
            for f in (0.7, 0.5, 0.3)
        ],
        pr.max(),
    )


print("UT dent centre, half widths mm at 70/50/30% depth", width(d, P))
s = np.load("work/ucsd/surf.npz")["bot"]
s = np.median(np.r_[s[:6].ravel(), s[-6:].ravel()]) - s
print("CT dent centre, half widths in full-res px /1000", width(s, 16 / 1000))


def warp(k, f, sc, cy, cx):
    """CT first-depth sampled at UT pixels, dent or damage centre free"""
    m = np.rot90(first, k)
    m = m[:, ::-1] if f else m
    ty, tx = np.indices(tof.shape)
    yy = (ty - cy) * P / (sc * 8) + m.shape[0] / 2
    xx = (tx - cx) * P / (sc * 8) + m.shape[1] / 2
    v = map_coordinates(np.nan_to_num(m, nan=-9), [yy, xx], order=0, cval=-9, mode="constant")
    return np.where(v < 0, np.nan, v)


r = []
yy, xx = np.where(L > 0.5)
c0 = (yy.mean(), xx.mean())
for k in range(4):
    for f in (0, 1):
        for sc in np.arange(0.012, 0.0201, 0.0005):
            for dy in range(-6, 7):
                for dx in range(-6, 7):
                    v = warp(k, f, sc, c0[0] + dy, c0[1] + dx)
                    g = np.isfinite(v) & np.isfinite(tof)
                    if g.sum() > 600:
                        r.append(
                            (
                                np.corrcoef(v[g], tof[g])[0, 1],
                                k * 90,
                                f,
                                round(sc * 1000, 1),
                                dy,
                                dx,
                                int(g.sum()),
                            )
                        )
r.sort(reverse=True)
for o in sorted({(a[1], a[2]) for a in r}):
    print(o, [q for q in r if (q[1], q[2]) == o][0])
b = r[0]
print(
    "scale curve",
    [
        (s, round(max(q[0] for q in r if q[3] == s and q[1:3] == b[1:3]), 3))
        for s in sorted({q[3] for q in r})
    ],
)
v = warp(b[1] // 90, b[2], b[3] / 1000, c0[0] + b[4], c0[1] + b[5])
q = lambda a: Image.fromarray(
    np.where(np.isfinite(a), 40 + 215 * np.clip(np.nan_to_num(a), 0, 1), 0).astype("u1")[
        30:120, 45:130
    ]
).resize((680, 720), 0)
im = Image.new("L", (1370, 720))
im.paste(q(tof), (0, 0))
im.paste(q(v), (690, 0))
im.save("work/ucsd/depth.png")
np.savez("work/ucsd/best.npz", b=np.array(b[:6]), c0=c0)
