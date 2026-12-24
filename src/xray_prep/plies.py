import numpy as np
from scipy.ndimage import median_filter, gaussian_filter


def ang(img, lo, hi):
    """fibre-direction score at 0,45,90,135 degrees (image x axis = 0, counter-clockwise with y up)"""
    a = img - gaussian_filter(img, 6)
    a = a * np.hanning(a.shape[0])[:, None] * np.hanning(a.shape[1])
    N = 512
    F = np.abs(np.fft.fftshift(np.fft.fft2(a, (N, N)))) ** 2
    y, x = np.indices((N, N)) - N // 2
    r = np.hypot(x, y) / N
    t = (np.degrees(np.arctan2(-y, x)) + 90) % 180  # fibres lie across the frequency direction
    return [
        F[(r > lo) & (r < hi) & (np.abs((t - q + 90) % 180 - 90) < 7)].mean()
        for q in (0, 45, 90, 135)
    ]


def show(name, S, n):
    S = np.log(np.array(S))
    S -= np.median(S, 0)
    S -= S.mean(1, keepdims=True)
    k = S.argmax(1)
    print(name, "from the impact side:", " ".join(["0", "45", "90", "-45"][i] for i in k))
    return S


V = np.load("work/ucsd/ct.npy", mmap_mode="r")
n, h, w = V.shape
C = np.load("work/ucsd/ctmax.npz")
top, bot = C["top"], C["bot"]
rs = [
    (slice(0, 230), slice(0, 300)),
    (slice(720, 950), slice(860, 1160)),
    (slice(0, 170), slice(900, 1160)),
]
A = np.zeros((60, 4))
cube = [np.array(V[:, a, b]).astype("f4") for a, b in rs]
for d in range(60):
    for q, (a, b) in zip(cube, rs):
        z = bot[a, b] - 10 - (d + 0.5) / 60 * (bot - top - 12)[a, b]
        i = np.clip(z.astype(int), 1, n - 2)
        yy, xx = np.indices(i.shape)
        A[d] += np.log(ang(sum(q[i + k, yy, xx] for k in (-1, 0, 1)), 0.03, 0.25))
Sc = show("X-ray", np.exp(A), 60)
Q = np.array(np.load("work/ucsd/env.npy", mmap_mode="r").reshape(211, 311, 2048)[25:200, 20:290])
fr = median_filter((Q[:, :, :700] > 4000).argmax(2), 3)
U = []
for d in range(60):
    k = 60 + int((d + 0.5) / 60 * 560)
    im = np.stack(
        [np.take_along_axis(Q, (fr + k + j)[:, :, None], 2)[:, :, 0] for j in range(-4, 5)]
    ).mean(0)
    im = np.minimum(im, np.percentile(im, 97))
    U.append(
        np.exp(
            np.mean(
                [
                    np.log(ang(im[a, b], 0.04, 0.35))
                    for a, b in ((slice(0, 175), slice(150, 270)), (slice(0, 175), slice(0, 85)))
                ],
                0,
            )
        )
    )
Su = show("Ultrasound", U, 60)


# best quarter turn / mirror by matching the two depth-by-direction tables, small depth offset allowed
def move(S, k, f):
    p = [0, 1, 2, 3]
    p = [(i - k) % 4 for i in p]
    S = S[:, p]
    return S[:, [0, 3, 2, 1]] if f else S  # one step here is 45 degrees


for f in (0, 1):
    for k in (0, 2):
        T = move(Sc, k, f)
        print(
            "quarter turn",
            k // 2,
            "mirror",
            f,
            "match",
            max(
                (
                    round(
                        float(
                            np.corrcoef(
                                T[max(0, -o) : 60 - max(0, o)][3:30].ravel(),
                                Su[max(0, o) : 60 - max(0, -o)][3:30].ravel(),
                            )[0, 1]
                        ),
                        3,
                    ),
                    o,
                )
                for o in range(-4, 5)
            ),
        )
