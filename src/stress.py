"""Score a saved surface model on changed images: dim, bright, blurred, noisy, tilted, and road cracks.

python src/stress.py trees KolektorSDD.zip CrackForest.zip models/vision.joblib
python src/stress.py net   KolektorSDD.zip CrackForest.zip
"""

import csv
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.io import loadmat
from scipy.ndimage import gaussian_filter, rotate

from vision import H, W, features, pixels, png, read, score, split


def cases(ks, cfd):
    """Yield each test condition as name, images, masks and image names."""
    z = zipfile.ZipFile(ks)
    names = sorted(n for n in z.namelist() if n.endswith(".jpg") and split(n) == "test")
    x, y = map(np.array, zip(*(read(z, n) for n in names)))
    y = y.reshape(-1, H, W)
    yield "Original", x, y, names
    yield "Dim", np.rint(x * 0.65).astype("uint8"), y, names
    yield "Bright", np.clip(x * 1.3, 0, 255).astype("uint8"), y, names
    yield "Blur", gaussian_filter(x.astype(float), (0, 1.2, 1.2)).astype("uint8"), y, names
    yield "Noise", np.clip(x + np.random.default_rng(47).normal(0, 10, x.shape), 0, 255).astype(
        "uint8"
    ), y, names

    def turn(x, order):
        """Rotate a stack by 5 degrees."""
        return rotate(x, 5, axes=(1, 2), reshape=False, order=order, mode="reflect")

    yield "Tilt", turn(x, 1), turn(y, 0), names
    z = zipfile.ZipFile(cfd)
    pics = {Path(n).stem: n for n in z.namelist() if n.lower().endswith(".jpg")}
    data = []
    ids = []
    for n in sorted(z.namelist()):
        if not n.endswith(".mat"):
            continue
        stem = Path(n).stem
        a = Image.open(io.BytesIO(z.read(pics[stem]))).convert("L")
        m = loadmat(io.BytesIO(z.read(n)), simplify_cells=True)["groundTruth"]["Segmentation"]
        assert m.shape == (a.height, a.width)
        mask = Image.fromarray((m == 2).astype("uint8") * 255)
        data.append(
            (
                pixels(a.transpose(Image.Transpose.ROTATE_90)),
                np.asarray(
                    mask.transpose(Image.Transpose.ROTATE_90).resize((W, H), Image.Resampling.BOX)
                )
                >= 64,
            )
        )
        ids.append(stem)
    assert len(ids) == 118
    yield "CrackForest", *map(np.array, zip(*data)), ids


def evaluate(fn, cut, key, args):
    """Score one model on every condition and save the counts."""
    results = {}
    rows = []
    for name, x, y, ids in cases(*args):
        p = fn(x)
        if name == "Original" and key == "unet":
            Path("app/data/neural.js").write_text(
                "const neural=" + json.dumps(dict(zip(ids, map(png, p)))) + ";"
            )
        pred = p >= cut
        counts = np.stack(
            [(pred & y).sum((1, 2)), (pred & ~y).sum((1, 2)), (~pred & y).sum((1, 2))], 1
        )
        rows.extend([[name, i, *c] for i, c in zip(ids, counts)])
        a, b, c = map(int, counts.sum(0))
        results[name] = [a, b, c, a / (a + b + c), a / max(1, a + b), a / max(1, a + c)]
        print(name, results[name], flush=True)
    Path(f"results/{key}.json").write_text(json.dumps(results))
    with open(f"results/{key}.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["condition", "image", "tp", "fp", "fn"])
        writer.writerows(rows)


if __name__ == "__main__":
    if sys.argv[1] == "trees":
        import joblib

        model, cut = joblib.load(sys.argv[4])
        evaluate(
            lambda x: np.array([score(model, features(a)).reshape(H, W) for a in x]),
            cut,
            "forest",
            sys.argv[2:4],
        )
    else:
        from neural import Net, predict, t

        ck = t.load("models/unet.pt", weights_only=True)
        net = Net()
        net.load_state_dict(ck["state"])
        evaluate(lambda x: predict(net, x), ck["threshold"], "unet", sys.argv[2:4])
