"""The travel-aware scan can be recomputed, obeys its budget, and is reported as it came out."""

import json
from pathlib import Path

import numpy as np
import pytest

import travel
import ultrasound
import weld

SAVED = json.loads(Path("results/travel.json").read_text())
SETTINGS = json.loads(Path("results/ussettings.json").read_text())


def text(file):
    return Path(file).read_text(encoding="utf-8")


def test_primary_result_can_be_recomputed():
    again = travel.score(names=[SAVED["primary"]])["cases"][SAVED["primary"]]
    saved = SAVED["cases"][SAVED["primary"]]
    for k in ("aware", "plain", "grid"):
        np.testing.assert_allclose(again[k]["iou"], saved[k]["iou"], atol=1e-6)
    assert again["aware_minus_grid"]["wins"] == saved["aware_minus_grid"]["wins"]


def test_verdict_follows_the_locked_rule():
    g = SAVED["cases"][SAVED["primary"]]["aware_minus_grid"]
    assert SAVED["holds"] == (g["ci"][0] > 0 and g["wins"] >= 5 and g["p"] < 0.05)
    assert not SAVED["holds"]


def test_no_penalty_gives_the_published_path():
    e, _, _ = travel.load(ultrasound.DEV[:1], 3)
    s = SETTINGS["Boundary"]
    published = ultrasound.run(e, np.zeros_like(e), "Boundary", s, 24)
    np.testing.assert_array_equal(travel.edge_path(e, s, 0, 24), published)


def test_search_never_uses_a_cell_it_has_not_visited():
    e, _, _ = travel.load(ultrasound.DEV[:1], 3)
    path = travel.edge_path(e, SETTINGS["Boundary"], 0.03, 20)
    hidden = np.ones_like(e, dtype=bool)
    np.put_along_axis(hidden, path, False, axis=1)
    changed = np.where(hidden, 1 - e, e)
    np.testing.assert_array_equal(travel.edge_path(changed, SETTINGS["Boundary"], 0.03, 20), path)


def test_budget_counts_travel_and_readings():
    path = np.array([[0, 1, 17, 34]])  # one cell right, one cell down, one diagonal
    np.testing.assert_allclose(travel.distance(path)[0], [0, 2, 4, 4 + 2 * 2**0.5])
    assert travel.readings(path, 10, 34).tolist() == [3]
    assert travel.readings(path, 10, 33.9).tolist() == [2]


@pytest.mark.parametrize("shape", [(4, 6), (9, 5), (2, 16)])
def test_grid_visits_each_point_once(shape):
    path = travel.grid_path(*shape)
    assert len(set(path.tolist())) == len(path) == shape[0] * shape[1]


def test_quoted_travel_numbers():
    results = text("docs/RESULTS.md")
    for name, c in SAVED["cases"].items():
        g = c["aware_minus_grid"]
        row = f"{c['budget']:.0f} mm | {c['aware']['mean']:.3f} | {c['plain']['mean']:.3f} | "
        row += (
            f"{c['grid']['mean']:.3f} | {g['mean']:+.3f} ({g['ci'][0]:+.3f} to {g['ci'][1]:+.3f})"
        )
        assert f"{row} | {g['wins']} of 6 |" in results, name
    gain = f"{SAVED['cases'][SAVED['primary']]['aware_minus_grid']['mean']:+.3f}"
    for page in ("README.md", "docs/REVIEW.md"):
        assert gain in text(page) and "four of six coupons" in text(page), page
    paper = text("paper/manuscript.html")
    assert f"counts travel gained {gain} but won on only 4 of 6 coupons and missed" in paper


def test_weld_scores():
    saved, again = json.loads(text("results/weld.json")), weld.summary()
    assert again["auc"]["top"]["auc"] == pytest.approx(saved["auc"]["top"]["auc"], abs=1e-9)
    assert (again["found"], again["false_alarms"]) == (saved["found"], saved["false_alarms"])
    results, readme = text("docs/RESULTS.md"), text("README.md")
    for name in ("top", "peak", "contrast"):
        s = saved["auc"][name]
        assert f"{s['auc']:.3f}" in results and f"({s['ci'][0]:.3f} to {s['ci'][1]:.3f})" in results
    assert f"flags {saved['found']} of {saved['defective']:,} defective" in results
    for name in ("top", "contrast"):
        assert f"{saved['auc'][name]['auc']:.3f}" in readme
    radiograph = json.loads(text("results/radiograph.json"))  # the same network, run separately
    assert radiograph["confusion"][1][1] == saved["found"]
    assert radiograph["auc"] == pytest.approx(saved["auc"]["top"]["auc"], abs=1e-5)
