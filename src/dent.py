"""Predict hidden damage size from a measured dent. Protocol: protocols/DENT_TEST.md

python src/dent.py features UAV_CAI_screening_v1.zip   writes data/dents.npz
python src/dent.py test                                scores the 24-ply coupons once
"""

import csv
import io
import json
import sys
import warnings
import zipfile
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel, DotProduct, WhiteKernel
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

PITCH = 0.094
yy, xx = np.indices((425, 425))
RAD = np.hypot(yy - 212, xx - 212) * PITCH
RINGS = [0, 0.75, 1.5, 2.5, 3.5, 5, 7, 9, 12, 15, 18]
THIN = ("c8", "q8", "c16", "q16")


def measure(m):
    """Dent map in mm (dent negative) to 18 numbers: depth, volume, bulge, three widths, two slopes, radial profile."""
    m = gaussian_filter(m, 2)
    m = m - np.median(m[RAD > 17])
    dep = max(-m[RAD < 4].min(), 1e-3)
    px = PITCH**2
    inside = RAD < 15
    prof = np.array([m[(RAD >= a) & (RAD < b)].mean() for a, b in zip(RINGS, RINGS[1:])])
    slope = np.hypot(*np.gradient(m, PITCH))
    wide = np.array([(m < -f * dep)[inside].sum() * px for f in (0.25, 0.5, 0.75)])
    return np.r_[
        np.log(dep),
        np.log(np.clip(-m, 0, None)[inside].sum() * px + 0.05),
        np.log(np.clip(m, 0, None)[inside].sum() * px + 0.05),
        np.log(np.sqrt(wide) + 0.1),
        np.log(slope[RAD < 6].max() + 1e-3),
        np.log(slope[(RAD > 4) & (RAD < 10)].mean() + 1e-3),
        np.arcsinh(prof / 0.02),
    ]


def features(path):
    """Pair every dent map with its measured damage area and save the measurements."""
    z = zipfile.ZipFile(path)
    root = "UAV_CAI_screening/data/processed/"
    out = dict(name=[], lay=[], t=[], area=[], x=[], small=[])
    table = {
        r["specimen"].lower(): r
        for r in csv.DictReader(io.StringIO(z.read(root + "cai_dataset.csv").decode("utf-8-sig")))
    }
    for n in sorted(z.namelist()):
        if "surface_maps/" not in n or not n.endswith(".npy"):
            continue
        r = table.get(n.split("/")[-1][:-4].lower())
        if not r or not r["delam_area_mm2"] or not r["thickness_mm"]:
            continue
        m = np.load(io.BytesIO(z.read(n)), allow_pickle=False)
        for k, v in zip(
            out,
            (
                r["specimen"],
                r["layup"],
                float(r["thickness_mm"]),
                float(r["delam_area_mm2"]),
                measure(m),
                m.reshape(85, 5, 85, 5).mean((1, 3)),
            ),
        ):
            out[k].append(v)
    np.savez_compressed(
        "data/dents.npz",
        **{k: np.array(v, dtype="f4" if k in ("small", "x") else None) for k, v in out.items()},
    )
    print(len(out["name"]), "coupons with map and damage area")


def scaled(X, h, a):
    """Divide lengths by plate thickness to the power a, for features stored on log or arcsinh scales."""
    x = X.astype(float).copy()
    x[:, [0, 1, 2, 6, 7]] -= a * np.log(h)[:, None]
    x[:, 8:] = np.arcsinh(np.sinh(x[:, 8:]) / h[:, None] ** a)
    return x


gp = lambda: make_pipeline(
    StandardScaler(),
    GaussianProcessRegressor(
        ConstantKernel(1) * RBF(5.0) + ConstantKernel(1) * DotProduct() + WhiteKernel(0.3),
        normalize_y=True,
        random_state=0,
    ),
)
ridge = lambda: make_pipeline(StandardScaler(), RidgeCV(np.logspace(-2, 4, 25)))
# input thickness power, output thickness power, model, columns
SPEC = {
    "Depth": (0.5, 0.5, gp, slice(0, 1)),
    "Shape, new thickness": (0.5, 1, ridge, slice(None)),
    "Shape, familiar thickness": (0, 0.5, gp, slice(None)),
}


def predict(spec, X, h, R, train, test):
    """Fit one model on the training coupons and predict damage radius for the test coupons."""
    if spec == "No dent":
        return np.full(test.sum(), (R[train] / h[train] ** 0.5).mean()) * h[test] ** 0.5
    a, b, f, c = SPEC[spec]
    x = scaled(X, h, a)[:, c]
    return (
        np.clip(f().fit(x[train], R[train] / h[train] ** b).predict(x[test]), 0, None)
        * h[test] ** b
    )


def margin(spec, X, h, R, dev, groups):
    """90% one-sided conformal margin from held-out development errors, in thickness-scaled units."""
    b = SPEC[spec][1]
    e = np.concatenate([(R[t] - predict(spec, X, h, R, dev & ~t, t)) / h[t] ** b for t in groups])
    return float(np.sort(e)[int(np.ceil(0.9 * (len(e) + 1))) - 1]), b


def compare(e1, e2, lay):
    """Difference in mean absolute error, with an interval that resamples coupons within each layup."""
    rng = np.random.default_rng(9)
    q = np.abs(e1) - np.abs(e2)
    idx = [np.flatnonzero(lay == l) for l in np.unique(lay)]
    s = [q[np.concatenate([rng.choice(i, len(i)) for i in idx])].mean() for _ in range(5000)]
    return [float(q.mean()), *np.percentile(s, [2.5, 97.5]).tolist()]


def test():
    """Score both questions once: A, a new plate thickness, and B, a familiar one."""
    assert not Path("results/dent.json").exists(), "The 24-ply coupons have already been scored"
    warnings.filterwarnings("ignore")
    d = np.load("data/dents.npz")
    lay = d["lay"].astype(str)
    h = d["t"] / 3.1
    R = np.sqrt(d["area"] / np.pi)
    X = d["x"]
    dev = np.isin(lay, THIN)
    thick = ~dev
    print(
        dev.sum(),
        "development,",
        thick.sum(),
        "test",
        {l: int((lay == l).sum()) for l in np.unique(lay[thick])},
        "| test radius mean",
        R[thick].mean().round(2),
        "sd",
        R[thick].std().round(2),
    )
    out = dict(
        test=int(thick.sum()),
        dev=int(dev.sum()),
        radius=[float(R[thick].mean()), float(R[thick].std())],
    )
    byt = [np.isin(lay, p) for p in (("c8", "q8"), ("c16", "q16"))]
    byl = [lay == l for l in THIN]
    for q, shape, groups in (
        ("A", "Shape, new thickness", byt),
        ("B", "Shape, familiar thickness", byl),
    ):
        res = {}
        err = {}
        for s in ("No dent", "Depth", shape):
            p = np.zeros(len(R))
            if q == "A":
                p[thick] = predict(s, X, h, R, dev, thick)
            else:
                for l in ("c24", "q24"):
                    p[lay == l] = predict(s, X, h, R, lay != l, lay == l)
            e = (p - R)[thick]
            err[s] = e
            r = dict(
                mae=float(np.abs(e).mean()),
                bias=float(e.mean()),
                r2=float(1 - (e**2).sum() / ((R[thick] - R[thick].mean()) ** 2).sum()),
                by={l: float(np.abs((p - R)[lay == l]).mean()) for l in ("c24", "q24")},
            )
            if s != "No dent":
                m, b = margin(s, X, h, R, dev, groups)
                up = (p + m * h**b)[thick]
                r.update(coverage=float((up >= R[thick]).mean()), upper_mean=float(up.mean()))
                out.setdefault("pred", {})[q + "|" + s] = dict(
                    p=p[thick].round(3).tolist(), up=up.round(3).tolist()
                )
            res[s] = r
            print(
                q,
                f"{s:26s}",
                {
                    k: (
                        round(v, 2)
                        if not isinstance(v, dict)
                        else {i: round(j, 2) for i, j in v.items()}
                    )
                    for k, v in r.items()
                },
            )
        g = compare(err[shape], err["Depth"], lay[thick])
        g2 = compare(err["Depth"], err["No dent"], lay[thick])
        out[q] = dict(models=res, shape_minus_depth=g, depth_minus_none=g2)
        print(q, "shape minus depth, mm", np.round(g, 2), "| depth minus no dent", np.round(g2, 2))
    out["name"] = d["name"][thick].astype(str).tolist()
    out["true"] = R[thick].round(3).tolist()
    Path("results/dent.json").write_text(json.dumps(out))


if __name__ == "__main__":
    features(sys.argv[2]) if sys.argv[1] == "features" else test()
