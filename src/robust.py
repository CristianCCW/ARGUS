"""Repeat U-Net training across seeds, with and without lighting augmentation.

    python src/robust.py train KolektorSDD.zip plain 38 runs
    python src/robust.py train KolektorSDD.zip robust 38 runs
    python src/robust.py report KolektorSDD.zip CrackForest.zip runs

"plain" repeats neural.py. "robust" changes two things only: training crops get random
exposure, sensor noise and blur, and the checkpoint is chosen on validation views at three
exposures (x0.6, x1, x1.35) instead of one. Test images never influence either choice.
"""

import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import torch as t
import torch.nn.functional as F
from scipy.ndimage import gaussian_filter

from neural import Net, dataset, inp, predict
from vision import H, W, measure

SEEDS = [38, 1, 2]


def relight(x, gain):
    """Multiply brightness and clip."""
    return np.clip(np.rint(x * gain), 0, 255).astype("uint8")


def augment(crop, rng):
    """Random blur, exposure and sensor noise."""
    z = crop.astype(float)
    if rng.random() < 0.3:
        z = gaussian_filter(z, rng.uniform(0, 1.5))
    z *= rng.uniform(0.5, 1.5)
    if rng.random() < 0.5:
        z = z + rng.normal(0, rng.uniform(0, 12), z.shape)
    return np.clip(np.rint(z), 0, 255).astype("uint8")


def best_cut(maps, y):
    """Cutoff with the best pooled IoU over several sets of predictions."""
    hist = sum(np.array([np.bincount(p[m], minlength=256) for m in [y, ~y]]) for p in maps)
    iou = measure(hist)[0]
    return int(iou.argmax()), float(iou.max())


def fit_net(path, kind, seed, folder):
    """Train one network and keep its best validation epoch."""
    t.manual_seed(seed)
    rng = np.random.default_rng(seed)
    _, x, y = dataset(path, "train")
    _, vx, vy = dataset(path, "val")
    views = [vx] if kind == "plain" else [relight(vx, g) for g in (0.6, 1, 1.35)]
    pos = np.argwhere(y)
    model = Net()
    opt = t.optim.AdamW(model.parameters(), lr=0.003)
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    best = -1
    log = []
    start = time.time()
    for epoch in range(1, 17):
        model.train()
        for _ in range(24):
            xx = []
            yy = []
            for j in range(12):
                i, r, c = pos[rng.integers(len(pos))] if j < 6 else rng.integers([len(x), H, W])
                r, c = np.clip([r, c] - rng.integers(0, 64, 2), 0, [H - 64, W - 64])
                idx = np.s_[i, r : r + 64, c : c + 64]
                flip = np.s_[:: rng.choice([-1, 1]), :: rng.choice([-1, 1])]
                crop = x[idx][flip]
                xx.append(crop if kind == "plain" else augment(crop, rng))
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
        print(kind, seed, epoch, cut, round(iou, 4), f"{time.time()-start:.0f}s", flush=True)
        if iou > best:
            best = iou
            t.save(
                dict(
                    state=model.state_dict(),
                    epoch=epoch,
                    threshold=cut,
                    val=iou,
                    kind=kind,
                    seed=seed,
                ),
                folder / f"{kind}-{seed}.pt",
            )
    (folder / f"{kind}-{seed}.json").write_text(json.dumps(log))


def load(path):
    """Load a checkpoint and its settings."""
    ck = t.load(path, weights_only=True)
    net = Net()
    net.load_state_dict(ck["state"])
    return net, ck


def choose(ks, folder):
    """Rule fixed before looking at any test result.

    Deploy the robust seed with the best three-exposure validation IoU, provided its clean
    validation IoU is no worse than the plain average minus one point. Otherwise keep plain-38."""
    _, vx, vy = dataset(ks, "val")
    rows = []
    for kind in ["plain", "robust"]:
        for seed in SEEDS:
            net, ck = load(Path(folder) / f"{kind}-{seed}.pt")
            cut = ck["threshold"]

            def iou(gain):
                """Validation IoU at one exposure."""
                p = predict(net, relight(vx, gain)) >= cut
                return float((p & vy).sum() / (p | vy).sum())

            rows.append(
                dict(
                    kind=kind,
                    seed=seed,
                    epoch=ck["epoch"],
                    cut=cut,
                    select=ck["val"],
                    clean=iou(1),
                    dim=iou(0.6),
                )
            )
            print(rows[-1], flush=True)
    plain = np.mean([r["clean"] for r in rows if r["kind"] == "plain"])
    top = max((r for r in rows if r["kind"] == "robust"), key=lambda r: r["select"])
    return rows, (top if top["clean"] >= plain - 0.01 else rows[0])


def report(ks, cfd, folder):
    """Score all six networks under every condition, and choose the one for the app on validation parts."""
    from stress import cases

    rows, pick = choose(ks, folder)
    print("deploy", pick["kind"], pick["seed"], flush=True)
    for r in rows:
        r["test"] = {}
        r["net"] = load(Path(folder) / f"{r['kind']}-{r['seed']}.pt")[0]
    parts = {}
    for name, x, y, ids in cases(ks, cfd):
        for r in rows:
            p = predict(r["net"], x) >= r["cut"]
            c = np.stack([(p & y).sum((1, 2)), (p & ~y).sum((1, 2)), (~p & y).sum((1, 2))], 1)
            a, b, m = map(int, c.sum(0))
            r["test"][name] = [a, b, m, a / (a + b + m), a / max(1, a + b), a / max(1, a + m)]
            if name != "CrackForest":
                parts[name, r["kind"], r["seed"]] = c.reshape(10, 8, 3).sum(1)
        print(name, [round(r["test"][name][3], 3) for r in rows], flush=True)
    # Resample test parts, average the three seeds inside each draw.
    idx = np.random.default_rng(123).integers(0, 10, (5000, 10))
    gain = {}
    for name in ["Original", "Dim", "Bright", "Blur", "Noise", "Tilt"]:

        def mean(kind):
            """Mean over the three seeds of one recipe."""
            v = [parts[name, kind, s][idx].sum(1) for s in SEEDS]
            return np.mean([a[:, 0] / a.sum(1) for a in v], 0)

        d = mean("robust") - mean("plain")
        point = (
            np.mean([r["test"][name][3] * (1 if r["kind"] == "robust" else -1) for r in rows]) * 2
        )
        gain[name] = [float(point), *np.percentile(d, [2.5, 97.5]).tolist()]
    print(gain)
    for r in rows:
        del r["net"]
    Path("results/seeds.json").write_text(
        json.dumps(
            dict(rows=rows, pick=[pick["kind"], pick["seed"]], chosen_val=pick["clean"], gain=gain),
            indent=1,
        )
    )
    tag = f"{pick['kind']}-{pick['seed']}"
    shutil.copy(Path(folder) / (tag + ".pt"), "models/unet.pt")
    shutil.copy(Path(folder) / (tag + ".json"), "results/epochs.json")


if __name__ == "__main__":
    if sys.argv[1] == "train":
        fit_net(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
    else:
        report(*sys.argv[2:5])
