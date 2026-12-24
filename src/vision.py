"""Train and evaluate the classical surface models on KolektorSDD.

python src/vision.py KolektorSDD.zip
"""

import base64
import csv
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter as box
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

W, H = 160, 400


def pixels(im):
    """Grayscale, 160 x 400."""
    return np.asarray(im.convert("L").resize((W, H), Image.Resampling.LANCZOS))


def features(a):
    """22 local contrast, variation and darkness features for each pixel."""
    a = a.astype("f")
    fs = [a]
    for w in (3, 9, 25):
        m = box(a, w)
        sd = np.sqrt(np.maximum(0, box(a * a, w) - m * m))
        fs.extend([m - a, sd, (m - a) / (sd + 2), box(a, (w, 1)) - a, box(a, (1, w)) - a])
    dark = np.maximum(0, box(a, 9) - a)
    for w in (5, 17):
        fs.extend([box(dark, w), box(dark, (w, 1)), box(dark, (1, w))])
    return np.stack(fs, -1).reshape(W * H, -1)


def read(z, n):
    """One photograph and its mask."""
    a = pixels(Image.open(io.BytesIO(z.read(n))))
    m = Image.open(io.BytesIO(z.read(n[:-4] + "_label.bmp"))).convert("L")
    y = np.asarray(m.resize((W, H), Image.Resampling.BOX)) >= 64
    return a, y.ravel()


def split(n):
    """Split by part number, so all views of a part stay together."""
    return ["test", "val", "train", "train", "train"][int(n[3:5]) % 5]


def fit(z, names):
    """Train three classifiers on the same sampled pixels."""
    rng = np.random.default_rng(26)
    xx = []
    yy = []
    for n in names:
        if split(n) != "train":
            continue
        a, y = read(z, n)
        j = np.union1d(np.flatnonzero(y), rng.choice(y.size, 520, replace=False))
        xx.append(features(a)[j])
        yy.append(y[j])
    x, y = np.vstack(xx), np.concatenate(yy)
    print("Training pixels", len(y), y.sum(), flush=True)
    assert y.sum() > 0
    return [
        make_pipeline(StandardScaler(), LogisticRegression(max_iter=300)).fit(x, y),
        ExtraTreesClassifier(
            n_estimators=24, min_samples_leaf=4, max_depth=18, n_jobs=4, random_state=4
        ).fit(x, y),
        HistGradientBoostingClassifier(
            max_iter=65, max_leaf_nodes=15, random_state=4, early_stopping=False
        ).fit(x, y),
    ]


def score(m, x):
    """Defect scores from 0 to 255."""
    return np.rint(m.predict_proba(x)[:, 1] * 255).astype("uint8")


def png(a):
    """A map as base64 PNG."""
    f = io.BytesIO()
    Image.fromarray(a.reshape(H, W).astype("uint8")).save(f, "PNG")
    return base64.b64encode(f.getvalue()).decode()


def measure(hist):
    """IoU, precision, recall and Dice at every cutoff, from score histograms."""
    tp, fp = hist[:, ::-1].cumsum(1)[:, ::-1]
    fn = tp[0] - tp
    return np.array(
        [
            tp / np.maximum(1, tp + fp + fn),
            tp / np.maximum(1, tp + fp),
            tp / np.maximum(1, tp + fn),
            2 * tp / np.maximum(1, 2 * tp + fp + fn),
        ]
    )


def run(path):
    """Choose cutoffs and the best model on validation parts, then score the test parts."""
    assert (
        hashlib.sha256(Path(path).read_bytes()).hexdigest()
        == "65dc621693418585de9c4467d1340ea7958a6181816f0dc2883a1e8b61f9d4dc"
    )
    z = zipfile.ZipFile(path)
    names = sorted(n for n in z.namelist() if n.endswith(".jpg"))
    assert len(names) == 399
    models = fit(z, names)
    import joblib

    labels = ["Logistic", "Extra Trees", "Gradient boosting"]
    for group in ["val", "test"]:
        records = []
        gallery = []
        for n in names:
            if split(n) != group:
                continue
            a, y = read(z, n)
            x = features(a)
            predictions = [score(m, x) for m in models]
            records.append(
                [np.stack([np.bincount(p[t], minlength=256) for t in [y, ~y]]) for p in predictions]
            )
            if group == "test":
                best = predictions[winner]  # noqa: F821, winner is set in the "val" pass
                gallery.append([n, png(a), png(y * 255), png(best)])
        counts = np.array(records)
        metrics = np.array([measure(h) for h in counts.sum(0)])
        if group == "val":
            thresholds = metrics[:, 0].argmax(1)
            val = metrics[np.arange(3), 0, thresholds]
            winner = int(val.argmax())
            joblib.dump(
                (models[winner], int(thresholds[winner])), "models/vision.joblib", compress=3
            )
            print("validation", len(records), thresholds, val, winner, flush=True)
    report = []
    for k, t in enumerate(thresholds):
        pos = counts[:, k, 0].sum(1) > 0
        fp = (counts[~pos, k, 1, t:].sum(1) > 0).sum()
        hits = (counts[pos, k, 0, t:].sum(1) > 0).sum()
        report.append([labels[k], int(t), val[k], *metrics[k, :, t], int(fp), int(hits)])
    print(report, len(gallery), pos.sum(), flush=True)
    groups = np.array([int(n[0][3:5]) for n in gallery])
    bypart = np.array([counts[groups == g, winner].sum(0) for g in np.unique(groups)])
    rng = np.random.default_rng(76)
    ci = np.percentile(
        [
            measure(bypart[rng.integers(10, size=10)].sum(0))[0, thresholds[winner]]
            for _ in range(2000)
        ],
        [2.5, 97.5],
    )
    summary = dict(
        report=report,
        winner=winner,
        ci=ci.tolist(),
        positive=int(pos.sum()),
        sizes={g: sum(split(n) == g for n in names) for g in ("train", "val", "test")},
    )
    Path("results/vision.json").write_text(json.dumps(summary, indent=2))
    Path("app/data/gallery.js").write_text(
        "const vision=" + json.dumps(dict(**summary, gallery=gallery)) + ";"
    )
    with open("results/image_split.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["image", "split"])
        w.writerows((n, split(n)) for n in names)
    with open("results/per_image.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["image", "model", "TP", "FP", "FN"])
        for row, rec in zip(gallery, counts):
            for label, t, h in zip(labels, thresholds, rec):
                w.writerow([row[0], label, h[0, t:].sum(), h[1, t:].sum(), h[0, :t].sum()])


if __name__ == "__main__":
    run(sys.argv[1])
