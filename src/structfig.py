"""Draw figures/structure_fix.png, the damage maps before and after the stiffener fix.

python src/structfig.py
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from panel import damage
from ultrasound import resample

z = np.load("data/structmaps.npz")
im = Image.new("RGB", (1500, 680), "white")
g = ImageDraw.Draw(im)
ft = ImageFont.load_default(24)
for i, s in enumerate(("D3", "D9", "D11")):
    for j, (k, t) in enumerate((("old", "first reading"), ("new", "new reading"))):
        m = z[f"{s}|{k}"]
        f = resample(np.nan_to_num(m), 0.6)
        u = resample(np.isnan(m).astype(float), 0.6) > 0.5
        a = damage(f, 0.5)
        v = np.repeat((25 + f * 230).astype("u1")[:, :, None], 3, 2)
        v[u] = (52, 92, 150)
        v[a] = (v[a] * 0.45 + np.array([140, 53, 80])).astype("u1")
        v = v[:, :290]
        im.paste(
            Image.fromarray(v).resize((740, int(740 * v.shape[0] / v.shape[1])), 0),
            (j * 760, i * 226 + 36),
        )
        g.text((j * 760, i * 226), f"{s}, {t}", fill="#1a3542", font=ft)
im.save("figures/structure_fix.png")
