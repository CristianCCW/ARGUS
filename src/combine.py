"""Phase 2 of BLIND_TEST.md: train on both products, then score both test sets once.

python src/combine.py train  KolektorSDD.zip KolektorSDD2.zip 38 runs2
python src/combine.py report KolektorSDD.zip KolektorSDD2.zip runs2
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import torch as t
import torch.nn.functional as F

from blind import dataset2, summary
from neural import Net, dataset, inp, predict
from robust import SEEDS, augment, best_cut, load, relight
from vision import H, W


def fit_both(ks, k2, seed, folder):
    """Train one network on crops drawn equally from both products."""
    t.manual_seed(seed)
    rng = np.random.default_rng(seed)
    _, x1, y1 = dataset(ks, "train")
    _, v1, w1 = dataset(ks, "val")
    _, x2, y2 = dataset2(k2, "train")
    hold = np.arange(len(x2)) % 5 == 4
    sets = [(x1, y1), (x2[~hold], y2[~hold])]
    pos = [np.argwhere(y) for _, y in sets]
    val = np.concatenate([v1, x2[hold]])
    vy = np.concatenate([w1, y2[hold]])
    # Clean views only add false positives, so all positive and every fourth clean validation view keeps epochs short.
    keep = vy.any((1, 2)) | (np.arange(len(vy)) % 4 == 0)
    val, vy = val[keep], vy[keep]
    views = [relight(val, g) for g in (0.6, 1, 1.35)]
    model = Net()
    opt = t.optim.AdamW(model.parameters(), lr=0.003)
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    best = -1
    log = []
    start = time.time()
    for epoch in range(1, 17):
        model.train()
        for _ in range(48):
            xx = []
            yy = []
            for j in range(12):
                s = j % 2
                x, y = sets[s]
                i, r, c = (
                    pos[s][rng.integers(len(pos[s]))] if j < 6 else rng.integers([len(x), H, W])
                )
                r, c = np.clip([r, c] - rng.integers(0, 64, 2), 0, [H - 64, W - 64])
                idx = np.s_[i, r : r + 64, c : c + 64]
                flip = np.s_[:: rng.choice([-1, 1]), :: rng.choice([-1, 1])]
                xx.append(augment(x[idx][flip], rng))
                yy.append(y[idx][flip])
            target = t.tensor(np.array(yy), dtype=t.float32)[:, None]
            out = model(inp(xx) + t.randn(12, 1, 1, 1) * 0.15)
            p = out.sigmoid()
            loss = (
                F.binary_cross_entropy_with_logits(out, target, pos_weight=t.tensor(7.0))
                + 1
                - (2 * (p * target).sum() + 1) / (p.sum() + target.sum() + 1)
            )
            opt.zero_grad()
            loss.backward()
            opt.step()
        cut, iou = best_cut([predict(model, v) for v in views], vy)
        log.append([epoch, cut, iou])
        print("both", seed, epoch, cut, round(iou, 4), f"{time.time()-start:.0f}s", flush=True)
        if iou > best:
            best = iou
            t.save(
                dict(
                    state=model.state_dict(),
                    epoch=epoch,
                    threshold=cut,
                    val=iou,
                    kind="both",
                    seed=seed,
                ),
                folder / f"both-{seed}.pt",
            )
    (folder / f"both-{seed}.json").write_text(json.dumps(log))


def report(ks, k2, folder):
    """Score the three trained networks on both test sets."""
    _, x1, y1 = dataset(ks, "test")
    _, x2, y2 = dataset2(k2, "test")
    out = []
    for seed in SEEDS:
        net, ck = load(Path(folder) / f"both-{seed}.pt")
        out.append(
            dict(
                seed=seed,
                epoch=ck["epoch"],
                cut=ck["threshold"],
                val=ck["val"],
                ksdd=summary(predict(net, x1), y1, ck["threshold"])[0],
                ksdd2=summary(predict(net, x2), y2, ck["threshold"])[0],
            )
        )
        print(out[-1], flush=True)
    Path("results/combined.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "train":
        fit_both(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
    else:
        report(*sys.argv[2:5])
