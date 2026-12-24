"""The app gives the same answers in the browser as the Python programs do."""

import base64
import csv
import io
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import browser
from assemble import net_choice, read
from build import features, panel

PAGES = Path("tests/pages")
PARTS = 4  # pages that share the slow tree comparison
needs_chrome = pytest.mark.skipif(not browser.chrome(), reason="Chrome is not installed")


def simulator_cases():
    """Flagged cells for every saved panel, strategy and four budgets."""
    data = json.loads(read("results/results.json"))
    weights = np.array(data["weights"])
    cases = []
    for demo in data["demos"]:
        _, cue, echo = panel(demo["seed"], demo["mode"])
        for policy, path in enumerate(demo["paths"]):
            for n in (1, 12, 24, 48):
                score = features(cue, echo, path[:n]) @ weights[:-1] + weights[-1]
                cases.append(
                    [demo["mode"], demo["seed"] - 5000, policy, n, int((score >= 0).sum())]
                )
    return cases


def pixel_counts(model):
    """True positives, false positives and false negatives on each original test photograph."""
    with open(f"results/{model}.csv") as file:
        views = [r for r in csv.DictReader(file) if r["condition"] == "Original"]
    return {r["image"]: [int(r[k]) for k in ("tp", "fp", "fn")] for r in views}


def expected():
    """What the page should show, worked out from the saved results."""
    tp, fp, fn = pixel_counts("unet")["kos40/Part5.jpg"]
    worst = {}
    for model in ("forest", "unet"):
        clean = {image: c[1] for image, c in pixel_counts(model).items() if c[0] + c[2] == 0}
        worst[model] = max(clean, key=clean.get)
    return dict(overlap=f"{100 * tp / (tp + fp + fn):.1f}%", falseAlarm=worst)


@pytest.fixture(scope="module")
def pages():
    """Run only requested pages, sequentially to avoid starving headless Chrome."""

    def page(name, **constants):
        head = "".join(f"const {k}={json.dumps(v)}\n" for k, v in constants.items())
        return head + (PAGES / name).read_text(encoding="utf-8")

    scripts = {
        "simulator": page("simulator.js", TESTS=simulator_cases()),
        "app": page("app.js", EXPECT=expected()),
    }
    for part in range(PARTS):
        scripts[f"trees{part}"] = page("trees.js", PART=part, PARTS=PARTS)
    return lambda name: browser.result(scripts[name])


@needs_chrome
def test_simulator(pages):
    assert pages("simulator") == "passed 288"


@needs_chrome
def test_trees_give_the_same_masks(pages):
    counts = [pages(f"trees{part}").split("/") for part in range(PARTS)]
    changed, pixels, flagged = (sum(map(int, column)) for column in zip(*counts, strict=True))
    assert (changed, pixels, flagged) == (0, 5_120_000, 11)


@needs_chrome
def test_every_tab(pages):
    counts = json.loads(read("results/unet.json"))["Original"][:3]
    assert pages("app") == "/".join(map(str, counts))


@needs_chrome
def test_no_startup_errors(tmp_path):
    log = browser.screenshot("", tmp_path / "start.png", (1280, 1000))
    assert "Uncaught" not in log and "could not start" not in log
    assert (tmp_path / "start.png").stat().st_size > 50_000


@needs_chrome
def test_works_without_3d():
    """Browsers without WebGL get a flat drawing with the same controls."""
    script = """{
      $("diveIn").click();
      placeCentre();
      drawHologram();
      const { width, height } = stageCanvas;
      const pixels = stageCanvas.getContext("2d").getImageData(0, 0, width, height).data;
      const drawn = pixels.some((value, i) => i % 4 === 1 && value > 120);
      report([holo.flat, holo.depth, drawn].join());
    }"""
    assert browser.result(script, "--disable-3d-apis") == "true,1,true"


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_network_gives_the_same_masks(tmp_path):
    gallery = json.loads(read("app/data/gallery.js")[13:-1])["gallery"]
    saved = json.loads(read("app/data/neural.js").split("=", 1)[1][:-1])
    with open(tmp_path / "images.bin", "wb") as file:
        for name, photo, _, _ in gallery:
            for picture in (photo, saved[name]):
                file.write(Image.open(io.BytesIO(base64.b64decode(picture))).tobytes())
    (tmp_path / "network.js").write_text(
        read("app/data/kernels.js") + read("app/network.js"), encoding="utf-8"
    )
    command = ["node", PAGES / "network.cjs", tmp_path, str(net_choice()[1])]
    done = subprocess.run(command, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "0/5120000"


def test_checkpoint_gives_the_saved_scores():
    torch = pytest.importorskip("torch")
    from neural import Net, predict

    gallery = json.loads(read("app/data/gallery.js")[13:-1])["gallery"][::8]
    saved = json.loads(read("app/data/neural.js").split("=", 1)[1][:-1])

    def picture(text):
        return np.asarray(Image.open(io.BytesIO(base64.b64decode(text))))

    model = Net()
    model.load_state_dict(torch.load("models/unet.pt", weights_only=True)["state"])
    again = predict(model, np.array([picture(photo) for _, photo, _, _ in gallery]))
    before = np.array([picture(saved[name]) for name, *_ in gallery])
    assert np.abs(again.astype(int) - before).max() <= 1
