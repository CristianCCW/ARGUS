"""A small two-level U-Net, and the original single-seed training run.

python src/neural.py KolektorSDD.zip
"""

import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import torch as t
import torch.nn.functional as F
from torch import nn

from vision import H, W, measure, read, split

t.set_num_threads(4)


def conv(a, b):
    """Two 3 x 3 convolutions with batch normalization."""
    return nn.Sequential(
        nn.Conv2d(a, b, 3, padding=1),
        nn.BatchNorm2d(b),
        nn.ReLU(),
        nn.Conv2d(b, b, 3, padding=1),
        nn.BatchNorm2d(b),
        nn.ReLU(),
    )


class Net(nn.Module):
    """Encoder and decoder with 8, 16 and 32 channels and two skip connections."""

    def __init__(self):
        super().__init__()
        self.a, self.b, self.c = conv(1, 8), conv(8, 16), conv(16, 32)
        self.d, self.e, self.out = conv(48, 16), conv(24, 8), nn.Conv2d(8, 1, 1)

    def forward(self, x):
        a = self.a(x)
        b = self.b(F.max_pool2d(a, 2))
        c = self.c(F.max_pool2d(b, 2))
        d = self.d(t.cat([b, F.interpolate(c, scale_factor=2)], 1))
        return self.out(self.e(t.cat([a, F.interpolate(d, scale_factor=2)], 1)))


def inp(x):
    """Images to a network input, roughly centered on zero."""
    return t.tensor(np.array(x), dtype=t.float32)[:, None] / 64 - 2


@t.no_grad()
def predict(model, x):
    """Defect scores from 0 to 255 for each image."""
    model.eval()
    return np.concatenate(
        [(model(b).sigmoid()[:, 0] * 255).round().byte().numpy() for b in inp(x).split(4)]
    )


def dataset(path, group):
    """Names, images and masks of one split."""
    z = zipfile.ZipFile(path)
    names = sorted(n for n in z.namelist() if n.endswith(".jpg") and split(n) == group)
    x, y = zip(*(read(z, n) for n in names))
    return names, np.array(x), np.array(y).reshape(-1, H, W)


def train(path):
    """Train for 16 epochs and keep the epoch with the best validation IoU."""
    t.manual_seed(38)
    rng = np.random.default_rng(38)
    _, x, y = dataset(path, "train")
    _, vx, vy = dataset(path, "val")
    pos = np.argwhere(y)
    model = Net()
    opt = t.optim.AdamW(model.parameters(), lr=0.003)
    best = -1
    log = []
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
                xx.append(x[idx][flip])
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
        scoremap = predict(model, vx)
        hist = np.array([np.bincount(scoremap[m], minlength=256) for m in [vy, ~vy]])
        iou = measure(hist)[0]
        cutoff = int(iou.argmax())
        print(epoch, cutoff, float(iou.max()), flush=True)
        log.append([epoch, cutoff, float(iou.max())])
        if iou.max() > best:
            best = iou.max()
            t.save(dict(state=model.state_dict(), epoch=epoch, threshold=cutoff), "models/unet.pt")
        Path("results/epochs.json").write_text(json.dumps(log))


if __name__ == "__main__":
    train(sys.argv[1])
