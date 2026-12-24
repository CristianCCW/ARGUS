# final alignment (outline fit), numbers and figure
import json, numpy as np
from scipy.ndimage import map_coordinates
from PIL import Image, ImageDraw, ImageFont

P = 0.508
L = np.load("work/ucsd/loss.npy")
out = L > 0.5
tof = np.load("work/ucsd/depths.npz")["tof"]
yy, xx = np.where(out)
c = (yy.mean(), xx.mean())
Z = np.load("work/ucsd/ctmask.npz")
T = lambda a: np.rot90(a, 3)[:, ::-1].astype(float)


def samp(a, px, s, dy, dx, K=1, order=0):
    ty, tx = (np.indices((out.shape[0] * K, out.shape[1] * K)) + 0.5) / K - 0.5
    return map_coordinates(
        T(a),
        [
            (ty - c[0] - dy) * P / (s * px) + a.shape[1] / 2 - 0.5,
            (tx - c[1] - dx) * P / (s * px) + a.shape[0] / 2 - 0.5,
        ],
        order=order,
        cval=0,
    )


iou = lambda a, b: float((a & b).sum() / (a | b).sum())
best = max(
    (iou(samp(Z["truth"], 2, s, dy, dx) > 0.5, out), s, dy, dx)
    for s in np.arange(0.0155, 0.0176, 0.00025)
    for dy in np.arange(-1.5, 2.1, 0.5)
    for dx in np.arange(-2, 1.1, 0.5)
)
v, s, dy, dx = best
at = lambda q: max(
    iou(samp(Z["truth"], 2, q, a, b) > 0.5, out)
    for a in np.arange(-2, 3.1, 0.5)
    for b in np.arange(-3, 1.1, 0.5)
)
r = dict(
    panel="TC-24-31-1",
    scale_mm=round(float(s), 5),
    iou=round(v, 3),
    iou_loose=round(iou(samp(Z["loose"], 2, s, dy, dx) > 0.5, out), 3),
    iou_strict=round(iou(samp(Z["strict"], 2, s, dy, dx) > 0.5, out), 3),
    iou_by_scale={str(q): round(at(q), 3) for q in (0.014, 0.015, 0.016, 0.017, 0.018)},
    ut_area=round(float(out.sum() * P * P)),
    ct_area=round(float(Z["truth"].sum() * (2 * s) ** 2)),
    view_mm=[round(2334 * float(s), 1), round(1917 * float(s), 1)],
)
print(r)
json.dump(r, open("outputs/ARGUS/xray_match.json", "w"), indent=1)
K = 8
M = samp(Z["truth"], 2, s, dy, dx, K) > 0.5
e = np.zeros_like(M)
for a in (1, 2, 3):
    e |= (M ^ np.roll(M, a, 0)) | (M ^ np.roll(M, a, 1))
B = lambda a: np.kron(a, np.ones((K, K)))
g = lambda a: np.repeat(np.clip(a, 0, 255).astype("u1")[:, :, None], 3, 2)
A = g(B(1 - L) * 255)
A[e] = (225, 30, 100)
w = (slice(28 * K, 118 * K), slice(46 * K, 130 * K))
ims = [
    A,
    g(samp(np.load("work/ucsd/ctmax.npz")["c"], 2, s, dy, dx, K, 1) * 5),
    g(np.where(B(np.isfinite(tof)), 40 + B(np.nan_to_num(tof)) * 215, 0)),
]
W = ims[0][w].shape[1]
H = ims[0][w].shape[0]
im = Image.new("RGB", (3 * W + 40, H + 40), "white")
d = ImageDraw.Draw(im)
ft = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 25)
for i, (a, t) in enumerate(
    zip(
        ims,
        (
            "Ultrasound, X-ray outline in pink",
            "X-ray: cracks at any depth",
            "Ultrasound: depth of first echo",
        ),
    )
):
    im.paste(Image.fromarray(a[w]), (i * (W + 20), 40))
    d.text((i * (W + 20), 0), t, fill="#1a3542", font=ft)
im.resize((im.width * 3 // 4, im.height * 3 // 4)).save("outputs/ARGUS/xray_match.png")
