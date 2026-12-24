"""Published numbers can be recomputed from the files in this folder."""

import csv
import json
import warnings
from pathlib import Path

import numpy as np
import pytest
from sklearn.metrics import average_precision_score

import dent
import panel
import ultrasound
import xray


def load(name):
    return json.loads(Path(f"results/{name}.json").read_text())


def rows(name):
    with open(f"results/{name}.csv") as file:
        return list(csv.DictReader(file))


def test_no_part_is_in_two_splits():
    split = rows("image_split")
    assert len(split) == 399
    assert len({(r["image"][:5], r["split"]) for r in split}) == 50


def test_tree_score_matches_per_image_counts():
    tested = [r for r in rows("per_image") if r["model"] == "Extra Trees"]
    tp, fp, fn = (sum(int(r[k]) for r in tested) for k in ("TP", "FP", "FN"))
    assert len(tested) == 80
    assert tp / (tp + fp + fn) == pytest.approx(load("vision")["report"][1][3])


@pytest.mark.parametrize("model", ["unet", "trees"])
def test_blind_score_matches_per_image_counts(model):
    tested = [r for r in rows("blind") if r["model"] == model]
    tp, fp, fn = (sum(int(r[k]) for r in tested) for k in ("tp", "fp", "fn"))
    assert len(tested) == 1004
    assert tp / (tp + fp + fn) == pytest.approx(load("blind")[model]["iou"])


def test_benchmark_scores_match_per_image_scores():
    saved = {r["name"]: r for r in load("benchmark")}
    assert len(saved) == 4
    for name, result in saved.items():
        tested = [r for r in rows("benchmark") if r["network"] == name]
        defective = np.array([r["defective"] == "1" for r in tested])
        score = np.array([float(r["score"]) for r in tested])
        assert (len(tested), defective.sum()) == (1004, 110)
        # Saved scores come from maps rounded to 1/255, hence the small tolerance.
        assert average_precision_score(defective, score) == pytest.approx(result["ap"], abs=0.003)


def test_dent_predictions():
    warnings.filterwarnings("ignore")
    saved, d = load("dent"), np.load("data/dents.npz")
    layup, thickness = d["lay"].astype(str), d["t"] / 3.1
    radius = np.sqrt(d["area"] / np.pi)
    tested = layup == "q24"
    thin = np.isin(layup, dent.THIN)
    assert not set(saved["name"]) & set(d["name"][thin].astype(str))
    order = np.isin(saved["name"], d["name"][tested])
    for question, spec, training in (
        ("A", "Shape, new thickness", thin),
        ("B", "Shape, familiar thickness", ~tested),
        ("B", "Depth", ~tested),
    ):
        again = dent.predict(spec, d["x"], thickness, radius, training, tested)
        before = np.array(saved["pred"][f"{question}|{spec}"]["p"])[order]
        assert np.abs(again - before).max() < 2e-3


def test_ultrasound_scores():
    settings = load("ussettings")
    echo, truth, cue, who = ultrasound.panels(np.load("data/usmaps.npz"), ultrasound.TEST, 40, 23)
    for kind in ("Grid", "Boundary"):
        score, _, _ = ultrasound.evaluate(
            echo, truth, cue, who, kind, settings[kind], settings["mapper"], ultrasound.TEST
        )
        assert score == pytest.approx(np.array(load("ultrasound")["strategies"][kind]["24"]["iou"]))


def test_stiffened_panel_site():
    settings = load("ussettings")
    echo, masks, _ = panel.build()[0]["D12"]
    cells = {"D12|echo": echo, **dict(zip(("D12|truth", "D12|loose", "D12|strict"), masks))}
    echo, truth, cue, who = xray.windows(cells, ["D12"], 40, 31)
    for kind in ("Grid", "Boundary"):
        path = ultrasound.run(echo, cue, kind, settings[kind], 24)
        overlap = ultrasound.iou(ultrasound.mapped(echo, path, settings["mapper"]), truth[0])
        again = xray.table(overlap, who, ["D12"]).mean()
        assert again == pytest.approx(load("panel")["sites"]["D12"]["iou"][kind], abs=1e-9)


def test_stiffener_maps():
    maps = np.load("data/structmaps.npz")

    def area(key):
        fine = ultrasound.resample(np.nan_to_num(maps[key]), 0.6)
        return panel.damage(fine, 0.5).sum() * 0.25

    for site, saved in load("structure")["sites"].items():
        assert area(f"{site}|old") == saved["old_area"]
        assert np.isnan(maps[f"{site}|new"]).mean() == pytest.approx(saved["unreadable"])
        if site != "D4":  # D4 is graded against three repeat scans instead
            assert area(f"{site}|new") == saved["area"]


def test_quoted_numbers_match_the_results():
    text = Path("README.md").read_text(encoding="utf-8")
    text += Path("docs/RESULTS.md").read_text(encoding="utf-8")
    quoted = [f"{v['mae']:.2f} mm" for q in "AB" for v in load("dent")[q]["models"].values()]
    quoted += [f"{v:.3f} |" for v in load("panel")["mean"].values()]
    quoted += [
        f"{v[k][0]:.3f}" for v in load("structure")["seeds"].values() for k in ("old", "new")
    ]
    quoted += [f"{np.mean(s['24']['iou']):.3f}" for s in load("ultrasound")["strategies"].values()]
    quoted += [f"{100 * load('blind')[k]['iou']:.1f}%" for k in ("unet", "trees")]
    for number in quoted:
        assert number in text, number


def test_quoted_benchmark_numbers():
    text = Path("docs/RESULTS.md").read_text(encoding="utf-8")
    networks = load("benchmark")
    for r in networks:
        kind, seed = r["name"].split("-")
        kind = "Pretrained" if kind == "pretrained" else "Random start"
        low, high = r["ap_ci"]
        row = f"| {kind}, seed {seed} | {r['ap']:.1%} ({low:.1%} to {high:.1%}) | {r['iou']:.1%} |"
        assert f"{row} {r['missed']} | {r['false_alarms']} |" in text
    ours = [r for r in networks if r["name"].startswith("pretrained")]
    ap, iou, missed, alarms = (
        np.mean([r[k] for r in ours]) for k in ("ap", "iou", "missed", "false_alarms")
    )
    assert f"mean** | **{ap:.1%}** | **{iou:.1%}** | {missed:.0f} | {alarms:.0f} |" in text
    for file in ("README.md", "protocols/README.md"):
        assert f"{ap:.1%}" in Path(file).read_text(encoding="utf-8")


def test_manuscript_quotes_the_network_counts():
    text = Path("paper/manuscript.html").read_text(encoding="utf-8")
    tp, fp, fn = load("unet")["Original"][:3]
    assert f"{tp:,} true positives, {fp:,} false positives and {fn:,} false negatives" in text


def test_quoted_false_alarms():
    marked = {}
    for model in ("unet", "forest"):
        views = [r for r in rows(model) if r["condition"] == "Original"]
        clean = [r for r in views if int(r["tp"]) + int(r["fn"]) == 0]
        marked[model] = sum(int(r["fp"]) > 0 for r in clean)
    network, trees = marked["unet"], marked["forest"]
    text = Path("docs/RESULTS.md").read_text(encoding="utf-8")
    assert f"on {network} of {len(clean)} clean views, against {trees} for Extra Trees" in text
    text = Path("paper/manuscript.html").read_text(encoding="utf-8")
    assert f"at least one pixel on {network} of {len(clean)} clean views" in text


def test_numbers_typed_into_the_manuscript():
    text = Path("paper/paper_template.html").read_text(encoding="utf-8")
    net = [r for r in rows("blind") if r["model"] == "unet"]
    tp, fp, fn = (np.array([int(r[k]) for r in net]) for k in ("tp", "fp", "fn"))
    defective = tp + fn > 0
    assert f"{(tp[defective] > 0).sum()} of {defective.sum()} defective images" in text
    assert f"{(fp[~defective] > 0).sum()} of {(~defective).sum()} clean ones" in text
    unreadable = [s["unreadable"] for s in load("structure")["sites"].values()]
    assert f"Between {min(unreadable):.0%} and {max(unreadable):.0%} of each test scan" in text


def test_keeping_the_dropped_site():
    maps = [s["iou"] for s in load("structure")["sites"].values() if s.get("iou")]
    maps.append(load("panel")["sites"]["D3"]["iou"])
    kept = xray.gap(*(np.array([m[k] for m in maps]) for k in ("Boundary", "Grid")))
    quote = "{:+.3f} ({:+.3f} to {:+.3f})".format(kept["mean"], *kept["ci"])
    assert quote in Path("docs/RESULTS.md").read_text(encoding="utf-8")


def test_app_contains_the_current_results():
    app = Path("ARGUS.html").read_text(encoding="utf-8")
    for name in ("panel", "structure"):
        assert json.dumps(load(name)) in app
    assert Path("app/data/scans.json").read_text() in app
