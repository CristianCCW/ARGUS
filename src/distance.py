"""Post hoc travel calculations on the frozen coupon routes, no tuning."""

import json
from pathlib import Path

import numpy as np

from ultrasound import TEST, group, panels, run


def distance(ids):
    """Straight moves between cell centers on the 2 mm replay grid."""
    return 2 * np.hypot(np.diff(ids // 16), np.diff(ids % 16)).sum(axis=1)


def analyze():
    data = np.load("data/usmaps.npz")
    echoes, _, cues, who = panels(data, TEST, 40, 23)
    settings = json.loads(Path("results/ussettings.json").read_text())
    out = {}
    for name in ("Grid", "Boundary", "Trust"):
        path = run(echoes, cues, name, settings[name], 24)
        if name == "Grid":
            path = path.reshape(-1, 4, 6).copy()
            path[:, 1::2] = path[:, 1::2, ::-1].copy()
            path = path.reshape(-1, 24)
        out[name] = group(distance(path), who, TEST).mean(axis=1).tolist()
    out["clean_windows"] = (
        group(
            distance(run(echoes, cues, "Boundary", settings["Boundary"], 24)),
            who,
            TEST,
            modes=("Clean",),
        )
        .mean(axis=1)
        .tolist()
    )
    return out


if __name__ == "__main__":
    results = analyze()
    for key, values in results.items():
        print(key, np.mean(values))
    Path("results/distance.json").write_text(json.dumps(results, indent=2))
