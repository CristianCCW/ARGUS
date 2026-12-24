"""Does the surface U-Net beat a simple measure on the weld X-rays?

python src/xray_baseline.py folder_of_staged_images    writes results/xray_baseline.json

Run after the labels were known, so it is a reality check and not a test. Three measures were tried.
"""

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from assemble import read


def measures(a):
    """Contrast, brightness and fine detail of one grayscale image."""
    a = a.astype(float)
    detail = np.abs(np.diff(a, axis=0)).mean() + np.abs(np.diff(a, axis=1)).mean()
    return a.std(), a.mean(), detail


def main(folder):
    """AUC of each measure, oriented as it falls: higher value means more suspicious."""
    rows = {}
    for name in ("radiograph", "radiograph_labels"):
        for line in read(f"results/{name}.csv").splitlines()[1:]:
            key, value = line.split(",")[:2]
            rows.setdefault(key, []).append(value)
    keys = sorted(rows)
    y = np.array([rows[k][1] != "NoDifetto" for k in keys])
    x = np.array([measures(np.load(Path(folder) / f"{k}.npy")) for k in keys])
    model = np.array([float(rows[k][0]) for k in keys])
    out = dict(
        n=len(keys),
        model=roc_auc_score(y, model),
        contrast=roc_auc_score(y, x[:, 0]),
        brightness=roc_auc_score(y, x[:, 1]),
        detail=roc_auc_score(y, x[:, 2]),
        note="Tried after the labels were known. An AUC under 0.5 means the measure points the other way.",
    )
    Path("results/xray_baseline.json").write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == "__main__":
    main(sys.argv[1])
