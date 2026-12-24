import csv
import json
from pathlib import Path

import pytest

from sensitivity import comparisons, eligibility


def study():
    return json.loads(Path("results/ultrasound.json").read_text())


def test_screen_never_certifies_novelty():
    assert eligibility("https://doi.org/10.5281/zenodo.4405277").startswith("REUSED")
    assert eligibility("https://zenodo.org/records/4405106/").startswith("REUSED")
    assert eligibility("new specimen").startswith("UNVERIFIED")


def test_saved_comparisons():
    with open("results/sensitivity.csv", newline="") as f:
        saved = list(csv.DictReader(f))
    actual = list(comparisons(study()))
    assert len(actual) == len(saved) == 72
    for row, output in zip(actual, saved, strict=True):
        assert {k: str(v) for k, v in row.items()} == output


def test_grid_not_driven_by_one_coupon():
    row = next(
        r
        for r in comparisons(study())
        if (r["budget"], r["cue"], r["baseline"]) == ("24", "All", "Grid")
    )
    assert row["wins"] == 6
    assert round(row["edge_minus_baseline"], 3) == 0.102
    assert row["min_leave_one_out"] > 0


def test_rejects_repeated_coupon():
    data = study()
    data["coupons"][0] = data["coupons"][1]
    with pytest.raises(ValueError):
        list(comparisons(data))


def test_rejects_missing_cue():
    data = study()
    data["strategies"]["Grid"]["24"]["iou"][0].pop()
    with pytest.raises(ValueError):
        list(comparisons(data))


def test_frozen_route_travel():
    from distance import analyze

    actual = analyze()
    saved = json.loads(Path("results/distance.json").read_text())
    for name, distances in actual.items():
        assert distances == pytest.approx(saved[name])
    assert actual["Grid"] == pytest.approx([128] * 6)
    assert sum(actual["Boundary"]) / 6 == pytest.approx(382.108339, abs=1e-5)


def test_deadline_includes_last_reading():
    import numpy as np

    from time_budget import DWELL, completed

    layout = np.array([1, 4, 6, 9, 12, 14])
    rows = [16 * r + (layout if i % 2 == 0 else layout[::-1]) for i, r in enumerate([2, 6, 10, 14])]
    for dwell in DWELL:
        assert completed(np.concatenate(rows)[None, :], dwell)[0] == 24


def test_time_sweep():
    from time_budget import compare

    with open("results/time_budget.csv", newline="") as f:
        expected = list(csv.reader(f))[1:]
    actual = list(compare())
    assert len(actual) == len(expected) == 8
    for row, saved in zip(actual, expected, strict=True):
        assert row == pytest.approx(list(map(float, saved)))
    assert actual[2][5] < 0 < actual[3][5]
