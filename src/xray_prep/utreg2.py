import numpy as np
from scipy.ndimage import gaussian_filter, uniform_filter1d, map_coordinates
from concurrent.futures import ProcessPoolExecutor

P = 0.508
D = 100


def cube():
    """local crack contrast on a flattened grid: depth from impact side (D bins) x 8 px cells, each ranked within its column"""
    V = np.load("work/ucsd/ct.npy", mmap_mode="r")
    n, h, w = V.shape
    C = np.load("work/ucsd/ctmax.npz")
    H, W = h // 8, w // 8
    out = np.zeros((D, H, W), "f4")
    T = C["top"][4::8, 4::8][:H, :W]
    B = C["bot"][4::8, 4::8][:H, :W]
    for a in range(0, H * 8, 128):
        lo, hi = max(0, a - 8), min(h, a + 136)
        v = gaussian_filter(np.array(V[:, lo:hi]).astype("f4"), (1, 2, 2))
        c = np.maximum(uniform_filter1d(v, 31, 0) - v - 9, 0)[
            :, a - lo : a - lo + min(128, H * 8 - a), : W * 8
        ]
        c = c.reshape(n, -1, 8, W, 8).mean((2, 4))
        r = slice(a // 8, a // 8 + c.shape[1])
        for d in range(D):
            z = B[r] - (d + 0.5) / D * (B[r] - T[r])
            i = np.clip(z, 0, n - 1).astype(int)
            yy, xx = np.indices(i.shape)
            out[d, r] = c[i, yy, xx]
    out[:6] = 0
    out[-5:] = 0
    return uniform_filter1d(out, 3, 0)


def job(a):
    k, f, q, tof, out, scales = a
    m = np.rot90(q, k, (1, 2))
    m = m[:, :, ::-1] if f else m
    ty, tx = np.indices(tof.shape)
    g = np.isfinite(tof) & out
    ty, tx, t = ty[g], tx[g], tof[g]
    yy, xx = np.where(out)
    c = (yy.mean(), xx.mean())
    r = []
    for sc in scales:
        for dy in np.arange(-7, 7.1, 1):
            for dx in np.arange(-7, 7.1, 1):
                i = ((ty - c[0] - dy) * P / (sc * 16) + m.shape[1] / 2 - 0.5).round().astype(int)
                j = ((tx - c[1] - dx) * P / (sc * 16) + m.shape[2] / 2 - 0.5).round().astype(int)
                ok = (i >= 0) & (j >= 0) & (i < m.shape[1]) & (j < m.shape[2])
                if ok.sum() < 0.5 * len(t):
                    continue
                col = m[:, i[ok], j[ok]]
                tt = t[ok]
                for o in (-0.06, -0.045, -0.03, -0.015, 0, 0.015, 0.03):
                    d = np.clip(((tt + o) * D).astype(int), 0, D - 1)
                    s = (col[d, np.arange(len(tt))]).sum() / len(t)
                    r.append((float(s), k * 90, f, round(sc * 1000, 2), float(dy), float(dx), o))
    return sorted(r, reverse=True)


if __name__ == "__main__":
    q = cube()
    np.save("work/ucsd/cube.npy", q)
    tof = np.load("work/ucsd/depths.npz")["tof"]
    L = np.load("work/ucsd/loss.npy")
    S = np.arange(0.0125, 0.0176, 0.0005)
    with ProcessPoolExecutor(4) as e:
        R = list(e.map(job, [(k, f, q, tof, L > 0.5, S) for f in (1, 0) for k in range(4)]))
    for r in R:
        print(
            "turn",
            r[0][1],
            "mirror",
            r[0][2],
            "best",
            [round(v, 3) for v in r[0]],
            "median",
            round(np.median([x[0] for x in r]), 3),
        )
    A = max(r[0] for r in R)
    r = next(r for r in R if r[0] == A)
    print(
        "scale curve",
        [(s, round(max(x[0] for x in r if x[3] == s), 3)) for s in sorted({x[3] for x in r})],
    )
    np.save("work/ucsd/reg.npy", np.array(A))
