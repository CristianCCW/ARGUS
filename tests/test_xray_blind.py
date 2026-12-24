"""The blind X-ray program recovers known damage, and refuses to run out of order."""

import io
import json
import tarfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from scipy.ndimage import gaussian_filter

import xray_blind as X


def test_the_saved_rehearsal_is_of_this_program():
    saved = json.loads(Path("results/xray_rehearsal.json").read_text())
    assert saved["program"] == X.sha(X.__file__) and all(saved["checks"].values())
    fit = saved["info"]["fit"]
    assert (fit["turn"], fit["mirror"]) == (270, 1)  # found by hand from the fiber directions
    note = Path("protocols/XRAY_REHEARSAL.md").read_text(encoding="utf-8")
    for value in (fit["overlap"], fit["next_best"], max(fit["by_scale"])):
        assert f"{value:.3f}" in note
    assert not X.OUT.exists() and not X.STARTED.exists()  # change this line once the test has run


def blob(y, x):
    """A lopsided outline, so that every turn and mirror looks different."""
    a = (y / 9) ** 2 + (x / 6) ** 2 < 1
    b = ((y - 5) / 4) ** 2 + ((x - 6) / 6) ** 2 < 1
    return a | b


@pytest.fixture(scope="module")
def panel():
    """Ultrasound loss, and X-ray outlines turned by 90 degrees, mirrored and shifted."""
    y, x = np.indices((140, 190)) * X.STEP - np.array([36, 48])[:, None, None]
    loss = gaussian_filter(blob(y, x).astype(float), 1)
    mm, (h, w) = 0.015, (1167, 958)  # the X-ray as it lies on the panel, before it is turned
    rows, cols = ((np.arange(n) - n / 2) * 2 * mm for n in (h, w))
    flat = blob(rows[:, None] + 1, cols[None] - 1)
    return loss, dict.fromkeys(X.CUTS, np.rot90(flat[:, ::-1])), mm


def test_alignment_undoes_the_turn_mirror_and_shift(panel):
    loss, masks, mm = panel
    views, info = X.align(loss, masks, mm)
    assert np.argmax(info["by_scale"]) == X.SCALES.index(1.0)
    assert info["by_scale"][1] > 0.95 > info["next_best"]
    v = views[1]
    y, x = np.indices(v["truth"].shape) * X.FINE + v["corner"][:, None, None]
    truth = blob(y - 36, x - 48)
    assert (truth & v["truth"]).sum() / (truth | v["truth"]).sum() > 0.95


def test_windows_read_echo_and_truth_at_the_same_place(panel):
    loss, masks, mm = panel
    views, _ = X.align(loss, masks, mm)
    E, Y, _, who = X.windows({"A": dict(loss=loss, views=views)}, 1, 1.5, count=10)
    dirty = np.array([m != "Clean" for _, m in who])
    e, y = E[dirty] > 0.5, Y[0][dirty]
    assert len(e) == 30 and ((y.sum(1) >= 3) & (y.sum(1) <= 230)).all()
    assert (e & y).sum() / (e | y).sum() > 0.93


def test_cell_size_rule():
    assert X.view_cells((958, 1167), 0.020) == 2.0
    assert X.view_cells((958, 1167), 0.014) == 1.5
    assert X.view_cells((958, 1167), 0.010) is None


def test_verdict_needs_every_scale_and_every_panel():
    good = dict(edge_minus=dict(Grid=dict(ci=[0.01, 0.1], wins=4)))
    bad = dict(edge_minus=dict(Grid=dict(ci=[-0.01, 0.1], wins=5)))
    few = dict(edge_minus=dict(Grid=dict(ci=[0.01, 0.1], wins=3)))
    assert X.verdict([good] * 6, 5)
    assert not X.verdict([good] * 5 + [bad], 5)
    assert not X.verdict([good] * 5 + [few], 5)
    assert not X.verdict([good] * 6, 4)


def archive(path, sizes):
    with tarfile.open(path, "w") as t:
        for name, size in sizes.items():
            for i in range(50):
                f = io.BytesIO()
                Image.new("L", size).save(f, "TIFF")
                m = tarfile.TarInfo(f"{name}{i:04d}.tif")
                m.size = f.tell()
                f.seek(0)
                t.addfile(m, f)


def test_picks_the_face_slices_from_before_loading(tmp_path):
    big, side = (120, 90), (120, 20)
    archive(
        tmp_path / "a.tar", {"p/Post failure/s": big, "p/Pre-Compression/s": big, "p/xz/s": side}
    )
    assert X.pick_stack(tmp_path / "a.tar")[1] == "p/Pre-Compression/s"


def test_run_refuses_without_a_rehearsal(tmp_path, monkeypatch):
    monkeypatch.setattr(X, "OUT", tmp_path / "out.json")
    monkeypatch.setattr(X, "REHEARSAL", tmp_path / "rehearsal.json")
    monkeypatch.setattr(X, "STARTED", tmp_path / "started.json")
    with pytest.raises(RuntimeError, match="rehearse"):
        X.test(tmp_path)
    ready = dict(program=X.sha(X.__file__), checks=dict(a=False))
    X.REHEARSAL.write_text(json.dumps(ready))
    with pytest.raises(RuntimeError, match="did not pass"):
        X.test(tmp_path)
    X.REHEARSAL.write_text(json.dumps(dict(ready, program="other")))
    with pytest.raises(RuntimeError, match="changed after"):
        X.test(tmp_path)
    X.OUT.write_text("{}")
    with pytest.raises(RuntimeError, match="already been scored"):
        X.test(tmp_path)


def test_empty_checks_and_repeat_start_are_blocked(tmp_path, monkeypatch):
    for name in ("OUT", "STARTED", "REHEARSAL"):
        monkeypatch.setattr(X, name, tmp_path / name)
    X.REHEARSAL.write_text(json.dumps(dict(program=X.sha(X.__file__), checks={})))
    with pytest.raises(RuntimeError, match="did not pass"):
        X.test(tmp_path)
    X.STARTED.write_text("[]")
    with pytest.raises(RuntimeError, match="previous attempt"):
        X.test(tmp_path)


def test_duplicate_archive(tmp_path):
    for suffix in ("", " (1)"):
        (tmp_path / f"bb02099887_4_1{suffix}.tar").touch()
    with pytest.raises(RuntimeError, match="duplicate"):
        X.archives(tmp_path, X.TEST[0])


@pytest.mark.parametrize("label", ["Fstack", "r1stack", "Post-Compression", "unmarked"])
def test_stage_must_be_identifiable_on_multistage_panels(tmp_path, label):
    path = tmp_path / "bb5227101n_4_1.tar"
    archive(path, {f"CT/{label}/s": (16, 16)})
    with pytest.raises(RuntimeError, match="pre-compression"):
        X.pick_stack(path)
