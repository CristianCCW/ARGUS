"""The frozen surface model on weld X-rays (RIAWELC), beside a one-line contrast baseline.

Exploratory. Nothing is trained or tuned, and no cutoff is changed.
    python src/weld.py predict testing_folder riawelc_manifest.csv   writes results/weld.csv
    python src/weld.py                                                writes results/weld.json
Images: github.com/stefyste/RIAWELC. Film of each tile: github.com/zw0597/PRISM-Net, splits/.
"""

import csv
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

NAMES = dict(peak="U-Net, highest pixel", top="U-Net, brightest 1%", contrast="Image contrast")


def predict_all(folder, manifest):
    """One row per tile: film, class, two network scores, and the spread of its gray values."""
    from PIL import Image

    from neural import predict
    from robust import load
    from vision import pixels

    listed = [r for r in csv.DictReader(open(manifest)) if r["official_split"] == "testing"]
    listed = {r["path"].split("testing/")[1]: r for r in listed}
    files = sorted(Path(folder).glob("*/*.png"))
    assert len(files) == len(listed) == 2443
    net, _ = load("models/unet.pt")
    rows = []
    for part in np.array_split(np.arange(len(files)), 50):
        images = [Image.open(files[i]) for i in part]
        maps = predict(net, np.array([pixels(im) for im in images])).reshape(len(part), -1)
        maps = np.sort(maps, axis=1)
        for i, im, m in zip(part, images, maps):
            r = listed[files[i].relative_to(folder).as_posix()]
            spread = np.asarray(im.convert("L"), dtype="f4").std()
            rows.append([r["film"], r["class"], m[-1], f"{m[-640:].mean():.4f}", f"{spread:.4f}"])
    with open("results/weld.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["film", "class", *NAMES])
        w.writerows(rows)


def summary(draws=2000):
    """AUC of each score. Intervals resample films, because tiles from one film overlap."""
    rows = list(csv.DictReader(open("results/weld.csv")))
    bad = np.array([r["class"] != "ND" for r in rows])
    film = np.array([r["film"] for r in rows])
    score = {k: np.array([float(r[k]) for r in rows]) for k in NAMES}
    groups = [np.flatnonzero(film == f) for f in np.unique(film)]
    rng = np.random.default_rng(2026)
    v = []
    while len(v) < draws:
        i = np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))])
        if 0 < bad[i].sum() < len(i):
            v.append([roc_auc_score(bad[i], s[i]) for s in score.values()])
    v = np.array(v)
    ci = lambda x: np.percentile(x, [2.5, 97.5]).tolist()
    cut = max(json.loads(Path("results/epochs.json").read_text()), key=lambda x: x[2])[1]
    flag = score["peak"] >= cut
    return dict(
        tiles=len(rows),
        films=len(groups),
        cutoff=cut,
        defective=int(bad.sum()),
        found=int((flag & bad).sum()),
        false_alarms=int((flag & ~bad).sum()),
        auc={
            k: dict(auc=roc_auc_score(bad, s), ci=ci(v[:, j]))
            for j, (k, s) in enumerate(score.items())
        },
        contrast_minus_top=ci(v[:, 2] - v[:, 1]),
        contrast_minus_peak=ci(v[:, 2] - v[:, 0]),
    )


if __name__ == "__main__":
    if sys.argv[1:2] == ["predict"]:
        predict_all(sys.argv[2], sys.argv[3])
    out = summary()
    Path("results/weld.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
