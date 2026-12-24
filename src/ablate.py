"""Switch off one skip connection of the U-Net at a time, and bootstrap its lead over Extra Trees.

python src/ablate.py KolektorSDD.zip
"""

import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch as t

from neural import Net, dataset, predict


def run(path):
    """Score the U-Net with its coarse, then its fine skip connection set to zero."""
    names, x, y = dataset(path, "test")
    ck = t.load("models/unet.pt", weights_only=True)
    model = Net()
    model.load_state_dict(ck["state"])
    out = {}
    for name, layer, num in [("coarse", model.d, 16), ("fine", model.e, 8)]:

        def block(module, args):
            """Forward hook that zeroes the skip channels."""
            z = args[0].clone()
            z[:, :num] = 0
            return (z,)

        hook = layer.register_forward_pre_hook(block)
        p = predict(model, x) >= ck["threshold"]
        hook.remove()
        out[name] = [int((p & y).sum()), int((p | y).sum()), float((p & y).sum() / (p | y).sum())]

    def group(n):
        """Test counts of one model, summed over the eight views of each part."""
        with open(f"results/{n}.csv") as f:
            rows = [r for r in csv.DictReader(f) if r["condition"] == "Original"]
        assert [r["image"] for r in rows] == names
        return (
            np.array([[int(r[k]) for k in ["tp", "fp", "fn"]] for r in rows])
            .reshape(10, 8, 3)
            .sum(1)
        )

    idx = np.random.default_rng(123).integers(0, 10, (5000, 10))

    def stats(a):
        """IoU of each row of [tp, fp, fn] counts."""
        return a[:, 0] / a.sum(1)

    a, b = [stats(group(n)[idx].sum(1)) for n in ["unet", "forest"]]
    out["unet_ci"], out["gain_ci"] = np.percentile([a, a - b], [2.5, 97.5], axis=1).T.tolist()
    print(out)
    Path("results/ablation.json").write_text(json.dumps(out))


if __name__ == "__main__":
    run(sys.argv[1])
