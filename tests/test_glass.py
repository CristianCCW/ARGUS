"""The glass-panel result follows from the locked program, the saved outlines and the locked rule."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

import glass
from assemble import read

SAVED = json.loads(read("results/glass.json"))
OUTLINES = Path("data/glass_outlines.json")


def test_the_outlines_are_the_scored_file():
    assert hashlib.sha256(OUTLINES.read_bytes()).hexdigest() == SAVED["sha256"]


def test_scoring_again_gives_the_same_numbers():
    again = glass.score(glass.load(OUTLINES))
    for readings, kinds in SAVED["strategies"].items():
        for kind, budgets in kinds.items():
            for budget, values in budgets.items():
                now = again["strategies"][readings][kind][budget]
                assert np.allclose(now["iou"], values["iou"], atol=1e-9)
                assert np.allclose(now["travel"], values["travel"], atol=1e-6)
    assert again["confirmed"] == SAVED["confirmed"]


def test_the_verdict_follows_the_locked_rule():
    table = SAVED["strategies"]["simulated"]
    edge, grid = (np.array(table[k]["24"]["iou"]) for k in ("Boundary", "Grid"))
    gain = SAVED["compare"]["simulated"]["24"]
    assert len(edge) == 9 and not SAVED["dropped"]
    assert gain["mean"] == pytest.approx((edge - grid).mean())
    assert gain["wins"] == (edge > grid).sum()
    assert SAVED["confirmed"] == (gain["low"] > 0 and gain["wins"] >= 8)


def test_it_refuses_a_second_run():
    with pytest.raises(AssertionError, match="already been scored"):
        glass.main(OUTLINES)


def test_routes_use_only_readings_already_taken():
    """Changing every reading that a route has not visited must not change the route."""
    import ultrasound as us

    demo = json.loads(read("app/data/glass.json"))["demos"][0]
    settings = json.loads(read("results/ussettings.json"))["Boundary"]
    echoes = np.array([demo["e"]])
    blank = np.zeros(echoes.shape)
    path = us.run(echoes, blank, "Boundary", settings, 24)
    other = 1 - echoes
    other[0, path[0]] = echoes[0, path[0]]
    assert (us.run(other, blank, "Boundary", settings, 24) == path).all()
