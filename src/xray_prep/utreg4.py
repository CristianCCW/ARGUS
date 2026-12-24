import numpy as np
from scipy.ndimage import map_coordinates
from concurrent.futures import ProcessPoolExecutor

P = 0.508
D = 100
q = np.load("work/ucsd/cube.npy")
q = q / (
    q.sum(0, keepdims=True) + 20
)  # share of a column's crack contrast, so strong cracks don't dominate
m = np.rot90(q, 3, (1, 2))[:, :, ::-1]
tof = np.load("work/ucsd/depths.npz")["tof"]
out = np.load("work/ucsd/loss.npy") > 0.5
yy, xx = np.where(out)
c = (yy.mean(), xx.mean())
mk = np.rot90(np.load("work/ucsd/ctmask.npz")["truth"], 3)[:, ::-1].astype(float)


def job(sc):
    g = np.isfinite(tof)
    ty, tx = np.where(g)
    t = tof[g]
    b = []
    o2 = []
    Y, X = np.indices(tof.shape)
    for dy in np.arange(-7, 7.1, 0.5):
        for dx in np.arange(-7, 7.1, 0.5):
            i = ((ty - c[0] - dy) * P / (sc * 16) + m.shape[1] / 2 - 0.5).round().astype(int)
            j = ((tx - c[1] - dx) * P / (sc * 16) + m.shape[2] / 2 - 0.5).round().astype(int)
            ok = (i >= 0) & (j >= 0) & (i < m.shape[1]) & (j < m.shape[2])
            if ok.mean() > 0.9:
                col = m[:, i[ok], j[ok]]
                tt = t[ok]
                av = col.mean(1)
                for o in (-0.015, 0, 0.015, 0.03):
                    d = np.clip(((tt + o) * D).astype(int), 0, D - 1)
                    b.append(
                        (float((col[d, np.arange(len(d))] - av[d]).mean() * 100), dy, dx, o)
                    )  # minus the same depths at shuffled positions
            M = (
                map_coordinates(
                    mk,
                    [
                        (Y - c[0] - dy) * P / (sc * 2) + mk.shape[0] / 2 - 0.5,
                        (X - c[1] - dx) * P / (sc * 2) + mk.shape[1] / 2 - 0.5,
                    ],
                    order=0,
                )
                > 0.5
            )
            o2.append((float((M & out).sum() / (M | out).sum()), dy, dx))
    return sc, max(b), max(o2)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as e:
        R = list(e.map(job, np.arange(0.0135, 0.0211, 0.0005)))
    for s, a, b in R:
        print(
            f"{s*1000:.1f} um  depth match {a[0]:.3f} at shift {a[1:3]} offset {a[3]}   outline IoU {b[0]:.3f} at {b[1:]}"
        )
