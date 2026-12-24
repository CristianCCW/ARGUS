"""Build the simulated scan challenge, then the app.

python src/build.py                        uses the saved signal features
python src/build.py measurement_data.zip   recomputes them first
"""

import csv
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

from assemble import assemble


def signals(path):
    """Reduce 344 ultrasonic recordings to amplitude and peak frequency."""
    assert hashlib.md5(Path(path).read_bytes()).hexdigest() == "beecc34761f81fff79d7447b08021f68"
    rows = []
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
            if not name.endswith(".txt"):
                continue
            lines = z.read(name).decode("latin1").splitlines()
            a = np.array(lines[8:], float)
            assert len(a) == int(lines[1].split()[-1]) and np.isfinite(a).all()
            a -= a.mean()
            rms = np.sqrt(np.mean(a * a))
            peak = np.argmax(abs(np.fft.rfft(a * np.hanning(len(a)))))
            rows.append([name, len(a), rms, peak * float(lines[0].split()[-1]) / len(a)])
    assert len(rows) == 344
    with open("data/signals.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "samples", "ac_rms", "peak_hz"])
        w.writerows(rows)
    return rows


xy = np.indices((16, 16)).reshape(2, -1).T
dist = np.linalg.norm(xy[:, None] - xy, axis=2)


def panel(seed, mode):
    """One simulated panel: true damage, camera cue and echo. The mode decides how the cue misleads."""
    rng = np.random.default_rng(seed)
    c = rng.uniform(3, 12, 2)
    r = rng.uniform(1.4, 3.6, 2)
    truth = (((xy - c) / r) ** 2).sum(1) < 1
    if mode == "Clean":
        truth[:] = False
    center = c + rng.normal(0, 0.9, 2) if mode == "Aligned" else np.where(c > 7.5, 3, 12)
    optical = np.exp(-np.sum((xy - center) ** 2, 1) / 10) * (mode != "Hidden")
    optical = np.clip(optical + rng.normal(0.1, 0.13, 256), 0, 1)
    echo = np.clip(0.22 + 0.49 * truth + rng.normal(0, 0.15, 256) + rng.normal(0, 0.045), 0, 1)
    return truth, optical, echo


def route(optical, echo, policy):
    """Yield 48 probe positions, one at a time."""
    # Only the selected echo may affect future choices.
    gap = np.full(256, 25.0)
    near = np.zeros(256)
    for k in range(48):
        score = gap.copy()
        if policy == "Camera":
            score = np.minimum(gap, 4) + 6 * optical
        if policy == "Adaptive" and k % 3 != 1:
            score = np.minimum(gap, 3) + 2 * optical + 6 * near
        score[gap == 0] = -1
        i = int(score.argmax())
        yield i
        gap = np.minimum(gap, dist[i])
        if echo[i] > 0.58:
            near = np.maximum(near, np.exp(-dist[i] ** 2 / 6))


def features(optical, echo, ids):
    """Five inputs per cell, from the cue and the echoes read so far."""
    d = dist[:, ids]
    j = np.argmin(d, 1)
    return np.column_stack(
        [
            optical,
            echo[np.array(ids)[j]],
            d.min(1),
            echo[np.array(ids)[j]] * np.exp(-d.min(1) ** 2 / 5),
            np.exp(-(d**2) / 4) @ (echo[ids] - 0.32),
        ]
    )


modes = ["Aligned", "Hidden", "Misleading", "Clean"]
policies = ["Adaptive", "Coverage", "Camera"]


def build():
    """Fit the damage model on 360 panels and score three strategies on 120 new ones per mode."""
    X, Y = [], []
    for s in range(360):
        y, o, e = panel(s, modes[s % 4])
        ids = list(route(o, e, policies[s % 3]))[: 1 + s % 47]
        X.append(features(o, e, ids))
        Y.append(y)
    model = LogisticRegression().fit(np.vstack(X), np.hstack(Y))
    weights = [*model.coef_[0], model.intercept_[0]]
    demos = []
    stats = []
    for mode in modes:
        scores = []
        for s in range(5000, 5120):
            y, o, e = panel(s, mode)
            paths = [list(route(o, e, p)) for p in policies]
            assert all(len(set(ids)) == 48 for ids in paths)
            if s < 5006:
                demos.append(
                    dict(
                        mode=mode,
                        seed=s,
                        y=y.astype(int).tolist(),
                        o=o.tolist(),
                        e=e.tolist(),
                        paths=paths,
                    )
                )
            row = []
            for ids in paths:
                pred = model.decision_function(features(o, e, ids[:24])) >= 0
                union = (pred | y).sum()
                row.append((pred & y).sum() / max(1, union) if y.any() else int(pred.any()))
            scores.append(row)
        a = np.array(scores)
        delta = a[:, 0] - a[:, 1]
        ci = np.percentile(
            np.random.default_rng(42).choice(delta, (2000, 120)).mean(1), [2.5, 97.5]
        )
        stats.append([mode, *a.mean(0), *ci])
    return dict(weights=weights, demos=demos, stats=stats)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        signals(sys.argv[1])
    data = build()
    with open("data/signals.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 344
    data["repeat"] = [
        [float(x["ac_rms"]) for x in rows if "positions_" + key + "/" in x["source"]]
        for key in ["unchanged", "changed"]
    ]
    assert all(len(x) == 10 for x in data["repeat"])
    for x in data["repeat"]:
        print("CV", np.std(x, ddof=1) / np.mean(x))
    print(data["stats"])
    Path("results/results.json").write_text(json.dumps(data, allow_nan=False))
    assemble()
