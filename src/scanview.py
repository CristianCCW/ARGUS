"""Prepare the Real ultrasound tab from finished results. Does not rescore the strategies.

python src/scanview.py check   proves routes ignore readings not yet taken
python src/scanview.py         writes app/data/scans.json
"""

import json
import sys

import numpy as np

from assemble import read
from ultrasound import KINDS, TEST, iou, mapped, panels, run

NAMES = dict(
    Grid="Regular grid",
    Coverage="Maximum spacing",
    Camera="Camera-led",
    Original="Original ARGUS rule",
    Bayesian="Bayesian optimization",
    Boundary="Edge search",
    Trust="ARGUS Trust",
)


def edge_gaps(res):
    """Edge search minus each rival, resampling coupons. Secondary: the protocol named Trust as the primary comparison."""
    s = lambda k: np.array(res["strategies"][k]["24"]["iou"]).mean(1)
    idx = np.random.default_rng(5).integers(0, len(TEST), (5000, len(TEST)))
    out = {}
    for k in KINDS:
        if k != "Boundary":
            q = s("Boundary") - s(k)
            out[k] = [
                float(q.mean()),
                *np.percentile(q[idx].mean(1), [2.5, 97.5]).tolist(),
                int((q > 0).sum()),
            ]
    return out


def main():
    """Save one panel per coupon and cue with its routes, plus the published tables."""
    res = json.loads(read("results/ultrasound.json"))
    S = res["settings"]
    E, Y, O, who = panels(np.load("data/usmaps.npz"), TEST, 40, 23)
    pick = []
    for c in TEST:
        for m in ("Aligned", "Hidden", "Misleading"):
            pick.append(who.index((c, m)))  # first panel drawn for each case
    e, y, o = E[pick], Y[pick], O[pick]
    paths = {}
    for k in KINDS:
        if k == "Grid":
            paths[k] = {n: run(e, o, k, {}, n)[0].tolist() for n in (12, 24, 48)}
        else:
            paths[k] = run(E, O, k, S[k], 48)[pick].tolist()
    check = {
        k: iou(mapped(e, run(E, O, k, S[k], 24)[pick], S["mapper"]), y).round(6).tolist()
        for k in KINDS
    }
    table = [
        dict(
            name=NAMES[k],
            cue=np.mean(r["24"]["iou"], 0).tolist(),
            mean=float(np.mean(r["24"]["iou"])),
            found=float(np.mean(r["24"]["hit"])),
        )
        for k, r in res["strategies"].items()
    ]
    out = dict(
        names=NAMES,
        mapper=S["mapper"],
        ceiling=float(np.mean(res["ceiling"])),
        table=table,
        trust=res["compare"],
        edge=edge_gaps(res),
        paths=paths,
        check=check,
        demos=[
            dict(
                coupon=who[i][0],
                cue=who[i][1],
                e=E[i].round(4).tolist(),
                o=O[i].round(3).tolist(),
                y="".join(map(str, Y[i].astype(int))),
            )
            for i in pick
        ],
    )
    open("app/data/scans.json", "w").write(json.dumps(out, separators=(",", ":")))
    for k, v in out["edge"].items():
        print("Edge search minus", NAMES[k], np.round(v, 3))


def check():
    """Scramble every unread cell and confirm that no route changes."""
    S = json.loads(read("results/ussettings.json"))
    E, Y, O, who = panels(np.load("data/usmaps.npz"), TEST, 4, 77)
    rng = np.random.default_rng(0)
    n = 0
    for k in KINDS:
        full = run(E, O, k, S[k], 24)
        for cut in (1, 6, 12, 18, 23):
            F = rng.random(E.shape)
            np.put_along_axis(
                F, full[:, :cut], np.take_along_axis(E, full[:, :cut], 1), 1
            )  # scramble every unread cell
            assert (run(F, O, k, S[k], 24)[:, : cut + 1] == full[:, : cut + 1]).all(), (k, cut)
            n += len(E)
        assert all(len(set(p)) == 24 for p in full), k
    print(n, "ultrasound route checks passed")


if __name__ == "__main__":
    check() if sys.argv[1:] == ["check"] else main()
