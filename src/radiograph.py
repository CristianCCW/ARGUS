"""One pass from blinded grayscale inputs to frozen scores, then join labels."""

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

COUNT = 2443
LOCK = Path("protocols/radiograph.lock.json")
FILES = [
    "protocols/RADIOGRAPH.md",
    "models/unet.pt",
    "src/neural.py",
    "src/vision.py",
    "src/radiograph.py",
    "results/epochs.json",
]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check():
    if json.loads(LOCK.read_text())["files"] != {s: digest(s) for s in FILES}:
        raise ValueError("Locked input mismatch")


def stage(root, folder):
    from PIL import Image

    paths = sorted(root.rglob("*.png"))
    assert root.name == "testing" and len(paths) == COUNT
    blind = folder / "blind"
    blind.mkdir(parents=True, exist_ok=False)
    labels = {}
    for p in paths:
        with Image.open(p) as im:
            a = np.asarray(im.convert("L"))
        key = hashlib.sha256(a.tobytes()).hexdigest()
        if key in labels:
            raise ValueError("Duplicate image. Stop before inference.")
        assert p.parent.name in {"Difetto1", "Difetto2", "Difetto4", "NoDifetto"}
        np.save(blind / key, a)
        labels[key] = p.parent.name
    (folder / "key.json").write_text(json.dumps(labels))


def infer(blind, output):
    from PIL import Image

    from neural import Net, predict, t
    from vision import pixels

    check()
    paths = sorted(blind.glob("*.npy"))
    assert len(paths) == COUNT
    checkpoint = t.load("models/unet.pt", map_location="cpu", weights_only=True)
    model = Net()
    model.load_state_dict(checkpoint["state"])
    cutoff = max(json.loads(Path("results/epochs.json").read_text()), key=lambda r: r[2])[1]
    with output.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "top_sum", "flag"])
        for i in range(0, COUNT, 32):
            batch = paths[i : i + 32]
            images = []
            for p in batch:
                a = np.load(p)
                assert hashlib.sha256(a.tobytes()).hexdigest() == p.stem
                images.append(pixels(Image.fromarray(a)))
            for p, pred in zip(batch, predict(model, images), strict=True):
                w.writerow([p.stem, int(np.partition(pred.ravel(), -640)[-640:].sum()), int(pred.max() >= cutoff)])
    output.with_suffix(".sha256").write_text(digest(output))


def score(output, key):
    from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score

    check()
    assert digest(output) == output.with_suffix(".sha256").read_text()
    labels = json.loads(key.read_text())
    with output.open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(labels) == COUNT and {r["id"] for r in rows} == set(labels)
    group = np.array([labels[r["id"]] for r in rows])
    y = group != "NoDifetto"
    v = np.array([int(r["top_sum"]) for r in rows]) / (640 * 255)
    flag = [int(r["flag"]) for r in rows]
    report = dict(
        n=len(rows), positives=int(y.sum()), prevalence=y.mean(), auc=roc_auc_score(y, v),
        ap=average_precision_score(y, v), confusion=confusion_matrix(y, flag).tolist(),
        predictions_sha256=digest(output), groups={},
    )
    for name in sorted(set(group[y])):
        use = (group == name) | ~y
        report["groups"][str(name)] = [int((group == name).sum()), roc_auc_score(y[use], v[use])]
    with Path("results/radiograph.json").open("x") as f:
        json.dump(report, f, indent=2)
    print(report)


if __name__ == "__main__":
    {"stage": stage, "infer": infer, "score": score}[sys.argv[1]](*map(Path, sys.argv[2:]))
