"""Verify the original sealed predictions without another forward pass."""

import csv
import hashlib
import json
from pathlib import Path

import pytest

import radiograph


def test_lock_and_predictions():
    radiograph.check()
    p = Path("results/radiograph.csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest() == (
        "403a2bdf06a63fd3f8fb1fbbd10ed557e29262da36f2929e1f1fa329c2a35606"
    )


def test_metrics_independent():
    with open("results/radiograph_labels.csv") as f:
        labels = {r["id"]: r["group"] for r in csv.DictReader(f)}
    with open("results/radiograph.csv") as f:
        rows = list(csv.DictReader(f))
    report = json.loads(Path("results/radiograph.json").read_text())
    assert len(rows) == len({r["id"] for r in rows}) == len(labels) == 2443
    positive, negative = [], []
    confusion = [[0, 0], [0, 0]]
    for row in rows:
        defect = labels[row["id"]] != "NoDifetto"
        (positive if defect else negative).append(int(row["top_sum"]))
        confusion[int(defect)][int(row["flag"])] += 1
    assert confusion == report["confusion"]
    pairs = sum((a > b) + 0.5 * (a == b) for a in positive for b in negative)
    assert pairs / (len(positive) * len(negative)) == pytest.approx(report["auc"])
    curve = json.loads(Path("results/review_curve.json").read_text())
    assert curve[-1] == [2443, 1843]
    previous = 0
    area = 0
    for n, found in curve:
        area += (found - previous) * found / n
        previous = found
    assert area / len(positive) == pytest.approx(report["ap"])


def test_simple_baseline_uses_the_same_images():
    base = json.loads(Path("results/xray_baseline.json").read_text())
    saved = json.loads(Path("results/radiograph.json").read_text())
    assert base["n"] == saved["n"]
    assert abs(base["model"] - saved["auc"]) < 1e-9
    assert base["contrast"] > saved["auc"]  # the page and the paper say that contrast wins
