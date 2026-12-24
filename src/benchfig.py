"""Save the per-image benchmark scores and draw figures/benchmark.png. Does not rescore anything.

    python src/benchfig.py cache/ runs3/

results/benchmark.csv lets anyone recompute the published numbers without the images. The figure
shows five defective test images with the network's outline. They are picked by rule, at the 10th,
30th, 50th, 70th and 90th percentile of image score, so weak detections appear as well as strong.
"""

import csv
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation

from benchmark import image_scores, load_split

PERCENTILES = (10, 30, 50, 70, 90)
FOUND, LABELED = (64, 255, 198), (255, 97, 146)
GAP = 10


def outline(mask):
    """Pixels just outside a mask."""
    return binary_dilation(mask, iterations=2) & ~mask


def save_scores(masks, runs):
    """One row per network and test image: its label and its score."""
    defective = masks.any((1, 2))
    with open("results/benchmark.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["network", "image", "defective", "score"])
        for settings in sorted(Path(runs).glob("*.json")):
            choice = json.loads(settings.read_text())
            # The saved maps are rounded to 1/255, so scores can differ from benchmark.json slightly.
            maps = np.load(settings.with_suffix(".npy")) / 255
            scores = image_scores(maps, choice["top_pixels"])
            for i, (label, value) in enumerate(zip(defective, scores)):
                writer.writerow([choice["name"], i, int(label), f"{value:.5f}"])


def main(cache, runs, name="pretrained-38"):
    """Write the table, then five photograph and outline pairs."""
    images, masks = load_split(cache, "test")
    save_scores(masks, runs)
    choice = json.loads((Path(runs) / f"{name}.json").read_text())
    maps = np.load(Path(runs) / f"{name}.npy")
    defective = np.flatnonzero(masks.any((1, 2)))
    scores = image_scores(maps[defective] / 255, choice["top_pixels"])
    ranked = defective[np.argsort(scores)]
    picks = [ranked[round(p / 100 * (len(ranked) - 1))] for p in PERCENTILES]
    tiles = []
    for index in picks:
        photo = np.array(images[index][::2, ::2])
        marked = photo.copy()
        marked[outline(masks[index])] = LABELED
        marked[outline(maps[index] / 255 >= choice["cutoff"])] = FOUND
        tiles += [photo, marked, np.full((len(photo), GAP, 3), 255, "u1")]
    Image.fromarray(np.hstack(tiles[:-1])).resize(
        (sum(t.shape[1] for t in tiles[:-1]) * 2, len(tiles[0]) * 2), Image.Resampling.LANCZOS
    ).save("figures/benchmark.png")
    print("test images", picks)


if __name__ == "__main__":
    main(*sys.argv[1:3])
