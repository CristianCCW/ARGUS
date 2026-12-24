"""Export the trees for the browser and evaluate the connected-region review rule.

python src/export.py KolektorSDD.zip
"""

import csv
import json
import sys
import zipfile
from pathlib import Path

import joblib
import numpy as np
from scipy.ndimage import label

from vision import H, W, features, read, score, split


def largest(mask):
    """Size in pixels of the largest connected region."""
    regions, n = label(mask.reshape(H, W), structure=np.ones((3, 3)))
    return int(np.bincount(regions.ravel())[1:].max(initial=0))


def main(path):
    """Write the trees as JavaScript, then choose the region cutoff on validation views."""
    model, t = joblib.load("models/vision.joblib")
    trees = []
    for tree in model.estimators_:
        a = tree.tree_
        trees.append(
            [
                a.feature.tolist(),
                a.threshold.tolist(),
                a.children_left.tolist(),
                a.children_right.tolist(),
                a.value[:, 0, 1].tolist(),
            ]
        )
    Path("app/data/trees.js").write_text(
        "const trees=" + json.dumps(trees, separators=(",", ":")) + ";"
    )
    z = zipfile.ZipFile(path)
    results = {}
    for group in ["val", "test"]:
        rows = []
        for n in sorted(z.namelist()):
            if not n.endswith(".jpg") or split(n) != group:
                continue
            a, y = read(z, n)
            p = score(model, features(a)) >= t
            rows.append([n, int(y.any()), largest(p), largest(p & y)])
        if group == "val":
            # maximize balanced accuracy, ties favor smaller cutoff
            def objective(c):
                """Balanced accuracy of flagging views with at least c connected pixels."""
                return sum(
                    np.mean([(r[2] >= c) == bool(v) for r in rows if r[1] == v]) for v in (0, 1)
                )

            cutoff = max(range(1, 101), key=objective)
        results[group] = dict(
            cutoff=cutoff,
            positive=sum(r[1] for r in rows),
            total=len(rows),
            hits=sum(r[2] >= cutoff and r[1] for r in rows),
            false=sum(r[2] >= cutoff and not r[1] for r in rows),
        )
        print(results[group], flush=True)
    Path("results/triage.json").write_text(json.dumps(results))
    with open("results/regions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["image", "has_defect", "largest_prediction", "largest_overlap"])
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1])
