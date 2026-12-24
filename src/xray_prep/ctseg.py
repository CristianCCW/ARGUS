import numpy as np
from scipy.ndimage import uniform_filter1d, gaussian_filter, median_filter, zoom
from PIL import Image

V = np.load("work/ucsd/ct.npy", mmap_mode="r")
n, h, w = V.shape
S = np.load("work/ucsd/surf.npz")
up = lambda a: gaussian_filter(
    np.pad(np.kron(a, np.ones((8, 8))), ((0, h - h // 8 * 8), (0, w - w // 8 * 8)), "edge"), 8
).astype("f4")
top, bot = up(S["top"]), up(S["bot"])
out = np.zeros((h, w), "f4")
dep = np.zeros((h, w), "i2")
for a in range(0, h, 96):  # strips keep memory small
    lo, hi = max(0, a - 6), min(h, a + 102)
    v = gaussian_filter(np.array(V[:, lo:hi]).astype("f4"), (0.8, 1.5, 1.5))
    c = uniform_filter1d(v, 31, 0) - v
    z = np.arange(n)[:, None, None]
    c[(z < top[None, lo:hi] + 12) | (z > bot[None, lo:hi] - 22)] = 0
    k = slice(a - lo, a - lo + min(96, h - a))
    out[a : a + 96] = c.max(0)[k]
    dep[a : a + 96] = c.argmax(0)[k]
np.savez("work/ucsd/ctmax.npz", c=out, dep=dep, top=top, bot=bot)
print(
    "percentiles",
    np.percentile(out, [1, 10, 25, 50, 75, 90, 99]).round(1),
    "corner",
    np.percentile(out[-150:, :150], [50, 90, 99]).round(1),
    np.percentile(out[:120, -150:], [50, 90, 99]).round(1),
)
d = np.where(out > np.percentile(out, 50), (dep - top) / (bot - top), 0)
im = Image.new("L", (1767, 725))
im.paste(Image.fromarray(np.clip(out * 5, 0, 255).astype("u1")).resize((880, 722)), (0, 0))
im.paste(Image.fromarray(np.clip(d * 255, 0, 255).astype("u1")).resize((880, 722)), (885, 0))
im.save("work/ucsd/seg.png")
