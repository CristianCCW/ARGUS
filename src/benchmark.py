"""Train a pretrained segmentation network on the official KolektorSDD2 split.

Protocol: BENCHMARK_TEST.md

    python src/benchmark.py cache  KolektorSDD2.zip cache/
    python src/benchmark.py train  cache/ resnet18-f37072fd.pth 38 runs3/
    python src/benchmark.py score  cache/ runs3/

"cache" decodes the images once. "train" sees the training split only and picks its epoch and
cutoffs on a held-out fifth of it. "score" opens the test split, once.
"""

import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from sklearn.metrics import average_precision_score, roc_auc_score
from torch import nn

HEIGHT, WIDTH = 640, 224  # close to the native 630 x 230, and divisible by 32
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)  # ImageNet statistics
STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
SEEDS = (38, 1, 2)
SMALL = (160, 400)  # width and height of the grid used by every earlier surface result
EPOCHS = 10
BATCH = 6
TOP_PIXELS = (1, 20, 100, 400)  # candidates for turning a map into one image score


class Residual(nn.Module):
    """The basic block of ResNet-18. Names match the official weight file."""

    def __init__(self, inputs, outputs, stride=1):
        super().__init__()
        self.conv1 = nn.Conv2d(inputs, outputs, 3, stride, 1, bias=False)
        self.bn1 = nn.BatchNorm2d(outputs)
        self.conv2 = nn.Conv2d(outputs, outputs, 3, 1, 1, bias=False)
        self.bn2 = nn.BatchNorm2d(outputs)
        self.downsample = None
        if stride != 1 or inputs != outputs:
            self.downsample = nn.Sequential(
                nn.Conv2d(inputs, outputs, 1, stride, bias=False), nn.BatchNorm2d(outputs)
            )

    def forward(self, x):
        shortcut = x if self.downsample is None else self.downsample(x)
        x = F.relu(self.bn1(self.conv1(x)), inplace=True)
        return F.relu(self.bn2(self.conv2(x)) + shortcut, inplace=True)


class SurfaceNet(nn.Module):
    """A ResNet-18 encoder with a light decoder. Returns defect logits at half resolution."""

    def __init__(self, weights=None):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 64, 7, 2, 3, bias=False)
        self.bn1 = nn.BatchNorm2d(64)
        self.layer1 = nn.Sequential(Residual(64, 64), Residual(64, 64))
        self.layer2 = nn.Sequential(Residual(64, 128, 2), Residual(128, 128))
        self.layer3 = nn.Sequential(Residual(128, 256, 2), Residual(256, 256))
        self.layer4 = nn.Sequential(Residual(256, 512, 2), Residual(512, 512))
        if weights:
            state = torch.load(weights, weights_only=True)
            missing, extra = self.load_state_dict(state, strict=False)
            assert not missing and set(extra) == {"fc.weight", "fc.bias"}, (missing, extra)
        self.squeeze = nn.ModuleList(nn.Conv2d(c, 48, 1) for c in (64, 64, 128, 256, 512))
        self.blend = nn.ModuleList(
            nn.Sequential(nn.Conv2d(48, 48, 3, 1, 1, bias=False), nn.BatchNorm2d(48), nn.ReLU())
            for _ in range(4)
        )
        self.head = nn.Conv2d(48, 1, 1)
        nn.init.constant_(self.head.bias, -4.0)  # defects are rare, so start near zero

    def forward(self, x):
        levels = [F.relu(self.bn1(self.conv1(x)), inplace=True)]
        x = F.max_pool2d(levels[0], 3, 2, 1)
        for layer in (self.layer1, self.layer2, self.layer3, self.layer4):
            x = layer(x)
            levels.append(x)
        x = self.squeeze[4](levels[4])
        for i in (3, 2, 1, 0):
            x = F.interpolate(x, size=levels[i].shape[2:], mode="bilinear", align_corners=False)
            x = self.blend[i](x + self.squeeze[i](levels[i]))
        return self.head(x)


def cache(archive, folder):
    """Decode every image and mask of both official splits to uint8 arrays."""
    archive, folder = zipfile.ZipFile(archive), Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for split in ("train", "test"):
        names = sorted(n for n in archive.namelist() if re.search(rf"(^|/){split}/\d+\.png$", n))
        images = np.empty((len(names), HEIGHT, WIDTH, 3), "u1")
        masks = np.empty((len(names), HEIGHT // 2, WIDTH // 2), "u1")
        small = np.empty((len(names), SMALL[1], SMALL[0]), "u1")
        for i, name in enumerate(names):
            image = Image.open(io.BytesIO(archive.read(name))).convert("RGB")
            mask = Image.open(io.BytesIO(archive.read(name[:-4] + "_GT.png"))).convert("L")
            images[i] = image.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
            masks[i] = mask.resize((WIDTH // 2, HEIGHT // 2), Image.Resampling.BOX)
            small[i] = mask.resize(SMALL, Image.Resampling.BOX)
        np.save(folder / f"{split}_images.npy", images)
        np.save(folder / f"{split}_masks.npy", masks)
        np.save(folder / f"{split}_small.npy", small)
        defective = int((masks >= 64).any((1, 2)).sum())
        print(split, len(names), "images,", defective, "defective", flush=True)


def load_split(folder, split):
    """Images stay on disk and are read as needed. Masks are booleans at half resolution."""
    images = np.load(Path(folder) / f"{split}_images.npy", mmap_mode="r")
    masks = np.load(Path(folder) / f"{split}_masks.npy") >= 64
    return images, masks


def to_tensor(images):
    x = torch.from_numpy(np.ascontiguousarray(images)).permute(0, 3, 1, 2).float() / 255
    return (x - MEAN) / STD


def augment(image, mask, rng):
    """Random flips, brightness, contrast and a little noise."""
    if rng.random() < 0.5:
        image, mask = image[::-1], mask[::-1]
    if rng.random() < 0.5:
        image, mask = image[:, ::-1], mask[:, ::-1]
    image = image.astype("f4")
    centre = image.mean()
    image = (image - centre) * rng.uniform(0.75, 1.3) + centre * rng.uniform(0.7, 1.35)
    if rng.random() < 0.3:
        image = image + rng.normal(0, rng.uniform(1, 6), image.shape)
    return np.clip(image, 0, 255).astype("u1"), mask


@torch.no_grad()
def predict(model, images, batch=8):
    """Defect probability maps at half resolution, averaged over a left-right flip."""
    model.eval()
    maps = []
    for start in range(0, len(images), batch):
        x = to_tensor(images[start : start + batch])
        p = model(x).sigmoid() + model(x.flip(3)).sigmoid().flip(3)
        maps.append((p[:, 0] / 2).numpy())
    return np.concatenate(maps)


def image_scores(maps, count):
    """Mean of the highest pixels in each map."""
    flat = maps.reshape(len(maps), -1)
    return np.partition(flat, -count, axis=1)[:, -count:].mean(1)


def best_cutoff(maps, masks):
    """Cutoff with the highest pooled overlap (IoU)."""
    cuts = np.linspace(0.05, 0.95, 37)
    values = []
    for cut in cuts:
        found = maps >= cut
        values.append((found & masks).sum() / max(1, (found | masks).sum()))
    return float(cuts[int(np.argmax(values))]), float(max(values))


def best_flag(scores, defective):
    """Image cutoff with the highest F1 score."""
    cuts = np.unique(scores)
    f1 = [
        2 * ((scores >= c) & defective).sum() / ((scores >= c).sum() + defective.sum())
        for c in cuts
    ]
    return float(cuts[int(np.argmax(f1))])


def train(folder, weights, seed, output):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    images, masks = load_split(folder, "train")
    held_out = np.arange(len(images)) % 5 == 4  # the same rule as BLIND_TEST.md, phase 2
    defective = masks.any((1, 2))
    positive = np.flatnonzero(defective & ~held_out)
    negative = np.flatnonzero(~defective & ~held_out)
    # All held-out defects, and every third clean view while training, to keep epochs short.
    clean = np.flatnonzero(~defective & held_out)
    quick = np.sort(np.concatenate([np.flatnonzero(defective & held_out), clean[::3]]))

    model = SurfaceNet(None if weights == "scratch" else weights)
    encoder = [
        p
        for n, p in model.named_parameters()
        if n.split(".")[0] not in ("squeeze", "blend", "head")
    ]
    decoder = [
        p for n, p in model.named_parameters() if n.split(".")[0] in ("squeeze", "blend", "head")
    ]
    optimizer = torch.optim.AdamW([{"params": encoder}, {"params": decoder}], weight_decay=1e-3)
    steps = EPOCHS * (2 * len(positive) // BATCH)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, [2e-4, 1e-3], total_steps=steps, pct_start=0.15
    )

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    name = ("scratch" if weights == "scratch" else "pretrained") + f"-{seed}"
    best, log, start = -1.0, [], time.time()
    for epoch in range(1, EPOCHS + 1):
        model.train()
        order = rng.permutation(
            np.concatenate([positive, rng.choice(negative, len(positive), replace=False)])
        )
        for step in range(2 * len(positive) // BATCH):
            pairs = [
                augment(images[i], masks[i], rng) for i in order[step * BATCH : (step + 1) * BATCH]
            ]
            target = torch.tensor(np.array([m for _, m in pairs]), dtype=torch.float32)[:, None]
            logits = model(to_tensor(np.array([x for x, _ in pairs])))
            p = logits.sigmoid()
            dice = 1 - (2 * (p * target).sum() + 1) / (p.sum() + target.sum() + 1)
            loss = (
                F.binary_cross_entropy_with_logits(logits, target, pos_weight=torch.tensor(3.0))
                + dice
            )
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            schedule.step()
        if epoch % 2 == 0 or epoch == EPOCHS:
            maps = predict(model, images[quick])
            cut, overlap = best_cutoff(maps, masks[quick])
            ap = average_precision_score(defective[quick], image_scores(maps, 20))
            log.append(dict(epoch=epoch, cutoff=cut, iou=overlap, ap=float(ap)))
            print(
                name, epoch, f"IoU {overlap:.3f} AP {ap:.3f} {time.time() - start:.0f}s", flush=True
            )
            if overlap > best:
                best = overlap
                torch.save(model.state_dict(), output / f"{name}.pt")

    # Final choices on the complete held-out fifth.
    model.load_state_dict(torch.load(output / f"{name}.pt", weights_only=True))
    hold = np.flatnonzero(held_out)
    maps = predict(model, images[hold])
    cut, overlap = best_cutoff(maps, masks[hold])
    ap = {
        k: float(average_precision_score(defective[hold], image_scores(maps, k)))
        for k in TOP_PIXELS
    }
    top = max(ap, key=ap.get)
    flag = best_flag(image_scores(maps, top), defective[hold])
    choice = dict(
        name=name,
        seed=seed,
        cutoff=cut,
        top_pixels=top,
        flag=flag,
        val_iou=overlap,
        val_ap=ap[top],
        log=log,
    )
    (output / f"{name}.json").write_text(json.dumps(choice, indent=1))
    print("chosen", {k: v for k, v in choice.items() if k != "log"}, flush=True)


def pooled_interval(counts, seed=2026):
    """95% interval of pooled IoU, resampling images."""
    draws = np.random.default_rng(seed).integers(0, len(counts), (2000, len(counts)))
    totals = np.array([counts[d].sum(0) for d in draws])
    return np.percentile(totals[:, 0] / totals.sum(1), [2.5, 97.5]).tolist()


def score(folder, runs, output="benchmark.json"):
    """Open the test split once and grade every saved network with its own saved choices."""
    assert not Path(output).exists(), "The benchmark has already been scored"
    images, masks = load_split(folder, "test")
    small = np.load(Path(folder) / "test_small.npy") >= 64
    defective = masks.any((1, 2))
    results = []
    for file in sorted(Path(runs).glob("*.json")):
        choice = json.loads(file.read_text())
        model = SurfaceNet()
        model.load_state_dict(torch.load(file.with_suffix(".pt"), weights_only=True))
        maps = predict(model, images)
        np.save(file.with_suffix(".npy"), np.rint(maps * 255).astype("u1"))
        scores = image_scores(maps, choice["top_pixels"])
        grid = torch.from_numpy(maps)[:, None]
        grid = F.interpolate(grid, size=SMALL[::-1], mode="bilinear", align_corners=False)[
            :, 0
        ].numpy()
        found = grid >= choice["cutoff"]
        counts = np.stack(
            [
                (found & small).sum((1, 2)),
                (found & ~small).sum((1, 2)),
                (~found & small).sum((1, 2)),
            ],
            1,
        )
        tp, fp, fn = counts.sum(0).tolist()
        flagged = scores >= choice["flag"]
        draws = np.random.default_rng(2026).integers(0, len(scores), (2000, len(scores)))
        ap_draws = [average_precision_score(defective[d], scores[d]) for d in draws]
        result = dict(
            name=choice["name"],
            ap=float(average_precision_score(defective, scores)),
            ap_ci=np.percentile(ap_draws, [2.5, 97.5]).tolist(),
            auroc=float(roc_auc_score(defective, scores)),
            iou=tp / (tp + fp + fn),
            iou_ci=pooled_interval(counts),
            precision=tp / max(1, tp + fp),
            recall=tp / max(1, tp + fn),
            missed=int((defective & ~flagged).sum()),
            false_alarms=int((~defective & flagged).sum()),
            choice={k: v for k, v in choice.items() if k != "log"},
        )
        results.append(result)
        print({k: v for k, v in result.items() if k != "choice"}, flush=True)
    Path(output).write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    command, *arguments = sys.argv[1:]
    if command == "cache":
        cache(*arguments)
    elif command == "train":
        train(arguments[0], arguments[1], int(arguments[2]), arguments[3])
    elif command == "score":
        score(*arguments)
