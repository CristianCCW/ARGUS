"""Prepare the Dent check tab from finished results. Does not rescore anything.

python src/dentview.py
"""

import base64
import json
from pathlib import Path

import numpy as np

from assemble import read

r = json.loads(read("results/dent.json"))
d = np.load("data/dents.npz")
names = list(d["name"].astype(str))
pick = range(3, len(r["name"]), 7)
demo = []  # every seventh test coupon
for i in pick:
    m = d["small"][names.index(r["name"][i])]
    m = m - np.median(np.r_[m[0], m[-1], m[:, 0], m[:, -1]])
    lo = float(min(m.min(), -0.02))
    demo.append(
        dict(
            name=r["name"][i],
            true=r["true"][i],
            depth=-float(m.min()),
            lo=lo,
            map=base64.b64encode(np.clip(255 * m / lo, 0, 255).astype("u1").tobytes()).decode(),
            **{
                k: [r["pred"]["B|" + s][q][i] for q in ("p", "up")]
                for k, s in (("Depth", "Depth"), ("Shape", "Shape, familiar thickness"))
            },
        )
    )
Path("app/data/dents.json").write_text(
    json.dumps(
        dict(demo=demo, A=r["A"], B=r["B"], test=r["test"], dev=r["dev"]), separators=(",", ":")
    )
)
print(len(demo), "coupons for the app")
