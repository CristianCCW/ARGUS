"""Exploratory time budgets on existing calibrated maps, without retuning."""

import csv
import json
from pathlib import Path

import numpy as np

from ultrasound import GP, TEST, group, iou, panels, run

SPEED = 50.0
DWELL = (0.0, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)


def completed(path, dwell):
    """Number visited by the instant an alternating 24-point grid finishes."""
    steps = np.hypot(np.diff(path // 16), np.diff(path % 16)) * 2
    travel = np.cumsum(steps, axis=1)
    arrival = travel / SPEED + dwell * np.arange(2, path.shape[1] + 1)
    return 1 + (arrival <= 128 / SPEED + 24 * dwell + 1e-10).sum(axis=1)


def compare():
    data = np.load("data/usmaps.npz")
    x, y, cues, who = panels(data, TEST, 40, 23)
    settings = json.loads(Path("results/ussettings.json").read_text())
    path = run(x, cues, "Boundary", settings["Boundary"], 24)
    mapper = settings["mapper"]
    model = GP([np.zeros(x.shape)], mapper["ell"])
    idx = np.arange(len(x))
    curve = []
    for cell in path.T:
        model.add(cell, x[idx, cell].astype("f4"))
        curve.append(iou(model.m[0] >= mapper["cut"], y))
    grid = json.loads(Path("results/ultrasound.json").read_text())["strategies"]["Grid"]
    baseline = np.array(grid["24"]["iou"]).mean(axis=1)
    for dwell in DWELL:
        count = completed(path, dwell)
        scores = np.array(curve)[count - 1, idx]
        edge = group(scores, who, TEST).mean(axis=1)
        yield [
            dwell,
            24 * dwell + 128 / SPEED,
            group(count, who, TEST).mean(),
            baseline.mean(),
            edge.mean(),
            (edge - baseline).mean(),
            int((edge > baseline).sum()),
        ]


if __name__ == "__main__":
    with open("results/time_budget.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            "dwell_s budget_s mean_queries grid_iou edge_iou edge_minus_grid wins".split()
        )
        writer.writerows(compare())
