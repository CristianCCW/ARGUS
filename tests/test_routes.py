"""No scan strategy may look at a reading it has not taken yet."""

import json
from pathlib import Path

import numpy as np

import scanview
from build import panel, policies, route


def test_simulated_routes_ignore_unread_cells():
    demos = json.loads(Path("results/results.json").read_text())["demos"]
    checks = 0
    for demo in demos:
        truth, cue, echo = panel(demo["seed"], demo["mode"])
        assert demo["y"] == truth.astype(int).tolist()
        for policy, saved in zip(policies, demo["paths"]):
            assert saved == list(route(cue, echo, policy))
            for n in (1, 12, 24, 48):
                changed = echo.copy()
                changed[np.setdiff1d(np.arange(256), saved[:n])] = 1
                assert list(route(cue, changed, policy))[:n] == saved[:n]
                checks += 1
    assert checks == 288


def test_ultrasound_routes_ignore_unread_cells(capsys):
    scanview.check()
    assert capsys.readouterr().out.startswith("3360 ")
