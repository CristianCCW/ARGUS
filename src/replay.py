"""Replay the scan strategies on a complete, registered grid from a CSV file. Controls no hardware.

python src/replay.py data/synthetic_example.csv
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

from build import features, policies, route


def evaluate(file, weights):
    """Check one CSV grid, then score each strategy on it after 24 readings."""
    grid = {}
    with open(file, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            r, c = int(row["row"]), int(row["col"])
            if not (1 <= r <= 16 and 1 <= c <= 16):
                raise ValueError("Outside grid")
            i = 16 * (r - 1) + c - 1
            if i in grid:
                raise ValueError("Duplicate position")
            a, b = float(row["cue"]), float(row["echo"])
            t = int(row["reference"])
            if not (0 <= a <= 1 and 0 <= b <= 1 and t in (0, 1)):
                raise ValueError("Invalid value")
            grid[i] = (a, b, t)
    if len(grid) != 256:
        raise ValueError("Incomplete grid")
    o, e, y = np.array([grid[i] for i in range(256)]).T
    for p in policies:
        ids = list(route(o, e, p))[:24]
        pred = features(o, e, ids) @ weights[:-1] + weights[-1] >= 0
        tp = int(y[pred].sum())
        fp = int(pred.sum()) - tp
        fn = int(y.sum()) - tp
        yield [Path(file).name, p, tp, fp, fn, tp / (tp + fp + fn) if tp + fp + fn else "NA"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    weights = json.loads(Path("results/results.json").read_text())["weights"]
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["panel", "strategy", "TP", "FP", "FN", "IoU"])
    for file in args.files:
        out.writerows(evaluate(file, weights))
