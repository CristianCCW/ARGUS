"""Export the U-Net weights for the browser, with batch normalization folded in.

python src/kernels.py
"""

import json
from pathlib import Path

import torch as t
from torch import nn

from neural import Net


def export():
    """Write every convolution as plain numbers to app/data/kernels.js."""
    ck = t.load("models/unet.pt", weights_only=True)
    net = Net()
    net.load_state_dict(ck["state"])
    net.eval()
    layers = []
    for group in [net.a, net.b, net.c, net.d, net.e]:
        for k in [0, 3]:
            l = nn.utils.fusion.fuse_conv_bn_eval(group[k], group[k + 1])
            layers.append([l.weight.flatten().tolist(), l.bias.tolist()])
    layers.append([net.out.weight.flatten().tolist(), net.out.bias.tolist()])
    Path("app/data/kernels.js").write_text(
        "const kernels=" + json.dumps(layers, separators=(",", ":")) + ";"
    )


if __name__ == "__main__":
    export()
