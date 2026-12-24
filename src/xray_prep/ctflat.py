import numpy as np
from scipy.ndimage import uniform_filter, median_filter, gaussian_filter
from PIL import Image

V = np.load("work/ucsd/ct.npy", mmap_mode="r")
n, h, w = V.shape
s = (
    np.array(V[:, : h // 8 * 8, : w // 8 * 8]).reshape(n, h // 8, 8, w // 8, 8).mean((2, 4))
)  # coarse columns for the surfaces
top = (s[:80] > 45).argmax(0).astype(float)
g = s[300:] > 105
bot = 300 + g.argmax(0).astype(float)
bot[~g.any(0)] = np.nan
print(
    "top",
    np.nanpercentile(top, [1, 25, 50, 75, 99]),
    "glass",
    np.nanpercentile(bot, [1, 25, 50, 75, 99]),
    "no glass",
    np.isnan(bot).mean(),
)
bot = np.where(np.isnan(bot), np.nanmedian(bot), bot)
top = gaussian_filter(median_filter(top, 9), 2)
bot = gaussian_filter(median_filter(bot, 9), 2)
np.savez("work/ucsd/surf.npz", top=top, bot=bot)
# flattened mean depth profile on corners (little damage)
D = 300
pr = []
for i in (4, 10, h // 8 - 12, h // 8 - 5):
    for j in (5, 12, w // 8 - 14, w // 8 - 6):
        z = top[i, j] + (bot[i, j] - top[i, j]) * np.linspace(0, 1, D)
        pr.append(np.interp(z, np.arange(n), s[:, i - 3 : i + 4, j - 3 : j + 4].mean((1, 2))))
p = np.mean(pr, 0)
p = p[20:-20] - np.convolve(p, np.ones(41) / 41, "same")[20:-20]
p = p[15:-15] * np.hanning(len(p) - 30)
F = np.abs(np.fft.rfft(p, 4096))
f = np.fft.rfftfreq(4096) * D
ok = (f > 8) & (f < 60)
k = np.argsort(-F * ok)[:400]
pk = []
for q in k:
    if all(abs(f[q] - r) > 2 for r in pk):
        pk.append(f[q])
print(
    "cycles through laminate, strongest first",
    np.round(pk[:8], 1),
    "laminate in slices",
    np.median(bot - top),
)
