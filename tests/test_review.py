"""The skeptical-review checks can be recomputed, and the text states them as they are."""

import json
from pathlib import Path

import numpy as np
import pytest

import review
import ultrasound

SAVED = json.loads(Path("results/review.json").read_text())


def text(*files):
    return "".join(Path(f).read_text(encoding="utf-8") for f in files)


def test_saved_checks_can_be_recomputed():
    data = np.load("data/usmaps.npz")
    again = dict(
        travel=review.travel(data),
        detection=review.detection(),
        calibration=review.calibration(data),
    )
    for name, result in again.items():
        assert_close(json.loads(json.dumps(result)), SAVED[name])


def assert_close(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            assert_close(a[k], b[k])
    elif isinstance(a, list):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            assert_close(x, y)
    else:
        assert a == (pytest.approx(b, abs=1e-6) if isinstance(b, float) else b)


def test_exact_test():
    assert review.sign_flip([0.1] * 6) == 1 / 64
    assert review.sign_flip([0.1, -0.1]) == 3 / 4
    assert review.sign_flip([-0.1] * 3) == 1


def test_strip_gate_ignores_the_rest_of_the_scan():
    """Changing lines beyond the strip changes only those lines. The published gate fails this."""
    rng = np.random.default_rng(0)
    scan = rng.normal(0, 1, (40, 504, 5))
    scan[:, 40] += 200  # front surface
    scan[:, 200] += 60  # back wall
    changed = scan.copy()
    changed[20:, 300] += 900  # a strong late echo, far from the strip
    before, after = (review.strip_backwall(s, True) for s in (scan, changed))
    np.testing.assert_array_equal(before[:, :20], after[:, :20])
    before, after = (ultrasound.backwall(s, True, False) for s in (scan, changed))
    assert not np.array_equal(before[:, :20], after[:, :20])


def test_quoted_review_numbers():
    results, readme = text("docs/RESULTS.md"), text("README.md")
    for n, r in SAVED["travel"].items():
        row = f"| {n} | {r['edge_iou']:.3f} | {r['edge_mm']:.0f} mm |"
        assert f"{row} {r['grid_iou']:.3f} | {r['grid_mm']:.0f} mm |" in results
    edge, grid = SAVED["travel"]["24"]["edge_mm"], SAVED["travel"]["24"]["grid_mm"]
    for page in (readme, text("paper/manuscript.html")):
        assert f"{edge:.0f} mm against {grid:.0f} mm" in page
    app = json.loads(text("results/distance.json"))  # the app shows this separate calculation
    assert np.mean(app["Boundary"]) == pytest.approx(edge)
    assert np.mean(app["Grid"]) == pytest.approx(grid)
    extra = (edge - SAVED["travel"]["48"]["grid_mm"]) / 24
    assert f"about {extra:.0f} mm" in results
    strip = SAVED["calibration"]["strip_only"]
    assert strip["wins"] == strip["sites"] == 6
    for page in (results, text("paper/manuscript.html")):
        assert f"{strip['mean']:+.3f}" in page
    draws = SAVED["redraw"]
    assert draws["all_six_win"] == draws["draws"] == 40
    assert f"between {draws['low']:+.3f} and {draws['high']:+.3f}" in results
    exact = SAVED["exact_tests"]
    for p in (f"{exact['coupons']['p']:.3f}", f"{exact['panel_first']['p']:.2f}"):
        assert f"p = {p}" in results
    assert f"p = {exact['panel_second_look']['p']:.3f}" in results
    nets = [v for k, v in SAVED["detection"]["networks"].items() if "missed" not in k]
    small = sorted((n[0]["found"] for n in nets), reverse=True)
    assert "found {}, {} and {} of 28".format(*small) in results
    assert all(n[3]["found"] == n[3]["of"] == 27 for n in nets)
    assert f"up to {SAVED['detection']['size_ranges'][0][1]} of 64,000" in results


def test_no_claim_of_current_lab_access():
    pages = text("README.md", "docs/FIELD_GUIDE.md", "app/home_panel.html", "ARGUS.html")
    for phrase in ("UF mentor", "The next step is a lab coupon"):
        assert phrase not in pages
    assert "I have no lab access now" in text("docs/FIELD_GUIDE.md")
