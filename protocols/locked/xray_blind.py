"""Blind test of the frozen scan strategies against X-ray CT on five unused panels.

Rules: protocols/XRAY_TEST.md, as amended by protocols/XRAY_AMENDMENT.md
    python src/xray_blind.py inventory FOLDER   file names, sizes and settings only, no images
    python src/xray_blind.py rehearse FOLDER    the opened panel TC-24-31-1 only
    python src/xray_blind.py run FOLDER         the five test panels, once

FOLDER holds the .tar files as downloaded from UC San Diego. Needs h5py.
"""

import hashlib
import io
import itertools
import json
import re
import sys
import tarfile
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import (
    binary_closing,
    binary_fill_holes,
    gaussian_filter,
    label,
    map_coordinates,
    median_filter,
    uniform_filter1d,
    zoom,
)
from scipy.signal import hilbert

import travel
from ultrasound import KINDS, iou, mapped, run, xy
from xray import CUES, FROZEN, gap, table

Image.MAX_IMAGE_PIXELS = None
OPENED = "TC-24-31-1"
# UC San Diego names each file by the page it comes from.
PAGES = {
    OPENED: "bb6046219p",
    "TC-24-31-2": "bb02099887",
    "TC-24-32-1": "bb1779969g",
    "TC-24-32-2": "bb2053008p",
    "TC-24-33-1": "bb6216868t",
    "TC-24-33-2": "bb5227101n",
}
TEST = [p for p in PAGES if p != OPENED]
PLIES = 24 * 0.1905  # mm, nominal thickness of the carbon plies
SCALES = (0.95, 1.0, 1.05, 1.1, 1.15, 1.2)  # times the scale the ply thickness implies
CELLS = (2.0, 1.75, 1.5, 1.25)  # mm, the largest that fits every panel is used for all
CUTS = dict(truth=22.5, loose=20.5, strict=26)  # gray levels chosen on TC-24-31-1 from CT alone
STEP = 0.508  # mm between ultrasound positions
FINE = 0.25  # mm, common grid for alignment
OUT = Path("results/xray_blind.json")
REHEARSAL = Path("results/xray_rehearsal.json")
STARTED = Path("results/xray_blind_started.json")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def archives(folder, panel):
    """The ultrasound and the X-ray slice archive of one panel, by the library's file names."""
    first = 3 if panel.startswith("TC-24-33") else 4  # these two pages have no photo archive
    found = {}
    for kind, number in (("ut", first), ("ct", first + 1)):
        hits = sorted(Path(folder).glob(f"*{PAGES[panel]}*_{number}_1*.tar"))
        require(hits, f"{panel}: {PAGES[panel]}_{number}_1.tar is not in {folder}")
        require(len(hits) == 1, f"{panel}: duplicate {kind} archives")
        found[kind] = hits[0]
    return found


def stacks(path):
    """Numbered TIFF series in an archive: {folder and name without number: {number: member}}."""
    groups = {}
    with tarfile.open(path) as t:
        for m in t:
            hit = re.search(r"^(.*?)(\d{1,4})\.tiff?$", m.name, re.I)
            if m.isfile() and hit:
                groups.setdefault(hit[1], {})[int(hit[2])] = m
    return {k: v for k, v in groups.items() if len(v) >= 50}


def picture_size(path, member):
    """Width, height, mode and resolution tags. Pillow reads only the header here."""
    with tarfile.open(path) as t, Image.open(t.extractfile(member)) as im:
        tags = {k: str(im.tag_v2.get(k)) for k in (282, 283, 296, 270, 305) if k in im.tag_v2}
        return im.size, im.mode, tags


def pick_stack(path):
    """Slices parallel to the panel face, from the scan made before compression loading."""
    groups = stacks(path)
    size = {k: picture_size(path, next(iter(v.values())))[0] for k, v in groups.items()}
    require(size, f"No CT series in {path}")
    largest = max(w * h for w, h in size.values())
    flat = [k for k, (w, h) in size.items() if w * h > 0.8 * largest]
    # "compression" itself contains "pre". Require a separate timing prefix.
    late = r"post|fail|run[ _-]*\d|(?:r\d+|f)stack(?:/|$)"
    early = r"(?:^|[^a-z])(?:pre(?:compression)?|initial|before)(?:[^a-z]|$)"
    candidates = [k for k in flat if not re.search(late, k, re.I)]
    marked = [k for k in candidates if re.search(early, k, re.I)]
    if marked:
        candidates = marked
    elif Path(path).name.startswith(("bb5227101n", "bb6216868t")):
        raise RuntimeError(f"No verified pre-compression CT series in {path}")
    require(len(candidates) == 1, f"Ambiguous CT series in {path}")
    name = candidates[0]
    return groups[name], name


def read_volume(path):
    """Slices as depth x height x width, averaged 2 x 2 in the plane."""
    members, name = pick_stack(path)
    order = {k: i for i, k in enumerate(sorted(members))}
    volume = None
    with tarfile.open(path) as t:
        for k, m in sorted(members.items(), key=lambda q: q[1].offset_data):
            a = np.asarray(Image.open(io.BytesIO(t.extractfile(m).read())))
            a = (a >> 8 if a.dtype == np.uint16 else a)[
                : a.shape[0] // 2 * 2, : a.shape[1] // 2 * 2
            ]
            a = a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3))
            if volume is None:
                volume = np.zeros((len(order), *a.shape), "u1")
            volume[order[k]] = a
    return volume, name


def surfaces(v, turned=False):
    """Gray levels of air and carbon, the plain face, and the inner face of the glass cloth."""
    n, h, w = v.shape
    s = v[:, : h // 8 * 8, : w // 8 * 8].reshape(n, h // 8, 8, w // 8, 8).mean((2, 4))
    profile = np.median(s, (1, 2))
    carbon = float(np.median(profile[n // 3 : 2 * n // 3]))
    air = float(min(profile[:5].mean(), profile[-5:].mean()))
    require(carbon - air > 10, "the slices do not reach air on either side")
    solid = s > (air + carbon) / 2
    top = solid.argmax(0).astype(float)
    bottom = n - 1.0 - solid[::-1].argmax(0)
    a, b = int(np.median(top)), int(np.median(bottom))
    k = int((b - a) * 0.15)
    plain, cloth = (np.median(s[q].max(0)) for q in (slice(a, a + k), slice(b - k, b + 1)))
    if plain > cloth and not turned:  # the glass cloth is on the first slices
        return surfaces(v[::-1], True)
    if cloth > 1.15 * carbon:
        glass = s > (carbon + cloth) / 2
        glass[: b - 2 * k] = False
        bottom = np.where(glass.any(0), glass.argmax(0), np.nan)
        bottom = np.where(np.isnan(bottom), np.nanmedian(bottom), bottom)
    smooth = lambda q: gaussian_filter(median_filter(q, 9), 2)
    return v, air, carbon, smooth(top), smooth(bottom)


def crack_map(v, top, bottom):
    """Strongest thin dark gap at any depth, for every position."""
    n, h, w = v.shape
    pad = ((0, h - h // 8 * 8), (0, w - w // 8 * 8))
    up = lambda a: gaussian_filter(np.pad(np.kron(a, np.ones((8, 8))), pad, "edge"), 8)
    top, bottom = up(top), up(bottom)
    out = np.zeros((h, w), "f4")
    z = np.arange(n)[:, None, None]
    for a in range(0, h, 96):  # strips keep memory small
        lo, hi = max(0, a - 6), min(h, a + 102)
        g = gaussian_filter(v[:, lo:hi].astype("f4"), (0.8, 1.5, 1.5))
        c = uniform_filter1d(g, 31, 0) - g
        c[(z < top[None, lo:hi] + 12) | (z > bottom[None, lo:hi] - 22)] = 0
        out[a : a + 96] = c.max(0)[a - lo : a - lo + min(96, h - a)]
    return out


def mend_streak(c, margin):
    """Fill a narrow streak that crosses the whole view, by interpolation from both sides."""
    ends = [np.median(c[:60], 0), np.median(c[-60:], 0)]
    bad = np.logical_and(*[e > np.median(e) + margin for e in ends])
    names, count = label(np.convolve(bad, np.ones(9), "same") > 0)
    c = c.copy()
    for i in range(1, count + 1):
        x = np.flatnonzero(names == i)
        lo, hi = x.min() - 6, x.max() + 7
        if hi - lo <= 140 and lo >= 20 and hi + 20 <= c.shape[1]:
            t = np.linspace(0, 1, hi - lo)[None]
            left, right = (
                c[:, s].mean(1, keepdims=True) for s in (slice(lo - 20, lo), slice(hi, hi + 20))
            )
            c[:, lo:hi] = left * (1 - t) + right * t
    return c


def read_ct(path, unit=None):
    """Damage outlines from the X-ray alone. unit is the gray contrast of the opened panel."""
    v, name = read_volume(path)
    v, air, carbon, top, bottom = surfaces(v)
    contrast = carbon - air
    gain = contrast / (unit or contrast)
    c = mend_streak(crack_map(v, top, bottom), 3 * gain)
    s = gaussian_filter(median_filter(c, 5), 5)
    height = float(np.median(bottom - top))
    mm = PLIES / height  # per full-resolution pixel, taking slices and pixels as equally spaced
    yy, xx = np.indices((21, 21)) - 10
    masks = {}
    for k, cut in CUTS.items():
        m = np.pad(s > cut * gain, 20)
        m = binary_fill_holes(binary_closing(m, yy**2 + xx**2 <= 100)[20:-20, 20:-20])
        parts, _ = label(m)
        area = np.bincount(parts.ravel()) * (2 * mm) ** 2
        masks[k] = m & (area[parts] >= 10)
    info = dict(stack=name, slices=len(v), contrast=contrast, height=height, mm=mm)
    return masks, dict(info, share=float(masks["truth"].mean()))


def waveforms(path):
    """The A-scans of one panel, positions x samples, and the settings stored with them."""
    import h5py
    from scipy.io import loadmat

    with tarfile.open(path) as t:
        for m in t:
            if not m.name.lower().endswith(".mat"):
                continue
            data = io.BytesIO(t.extractfile(m).read())
            try:
                f = h5py.File(data, "r")
            except OSError:
                data.seek(0)
                f = loadmat(data)
            if "AScan" in f:
                a = np.asarray(f["AScan"])
                return a if a.shape[0] > a.shape[1] else a.T
    raise RuntimeError(f"no AScan in {path}")


def layout(env):
    """Rows and columns of the scan: the shape near the panel's size with the smoothest maps."""
    maps = [env.max(1), env.argmax(1).astype("f4"), env.mean(1)]  # strength, arrival, energy
    maps = [np.clip(q, *np.percentile(q, [2, 98])) for q in maps]
    best = []
    for r in range(150, 400):
        c = len(env) // r
        if r * c == len(env) and 85 < min(r, c) * STEP < 125 and 130 < max(r, c) * STEP < 175:
            rough = 0
            for q in maps:
                q = q.reshape(r, c)
                steps = np.abs(np.diff(q, axis=0)).mean() + np.abs(np.diff(q, axis=1)).mean()
                rough += steps / max(q.std(), 1e-6)
            best.append((rough, r, c))
    require(best, f"{len(env)} positions do not fit a panel")
    return min(best)[1:]


def read_ut(path):
    """Back-wall loss, 0 to 1, over the middle of the panel. Gates come from its undamaged frame."""
    a = waveforms(path)
    env = np.empty(a.shape, "f4")
    for i in range(0, len(a), 4096):
        b = a[i : i + 4096].astype("f4")
        env[i : i + 4096] = np.abs(hilbert(b - np.median(b[:, -200:], 1, keepdims=True), axis=1))
    r, c = layout(env)
    env = env.reshape(r, c, -1)
    if r > c:
        env = env.transpose(1, 0, 2)
    r, c = env.shape[:2]
    env = env[40 : r - 31, 60 : c - 61]  # away from the pads that hold the panel
    r, c = env.shape[:2]
    y, x = np.indices((r, c))
    frame = np.maximum(abs(y - r / 2), abs(x - c / 2)) > 55  # 28 mm from the impact point
    front = median_filter((env > 0.5 * np.median(env.max(2))).argmax(2), 5)
    e = env[frame]
    rows = np.arange(len(e))[:, None]
    near = e[rows, np.minimum(front[frame][:, None] + np.arange(400, 800), e.shape[1] - 1)]
    delay = 400 + int(np.median(near, 0).argmax())
    span = np.minimum(front[frame][:, None] + delay + np.arange(-80, 81), e.shape[1] - 1)
    t = front[frame] + delay - 80 + e[rows, span].argmax(1)
    plane = np.c_[x[frame], y[frame], np.ones(frame.sum())]
    keep = np.ones(len(t), bool)
    for _ in range(6):
        fit = np.linalg.lstsq(plane[keep], t[keep], rcond=None)[0]
        off = np.abs(t - plane @ fit)
        keep = off <= max(5, 3 * np.median(off))
    gate = (fit[0] * x + fit[1] * y + fit[2]).round().astype(int)
    amp = np.take_along_axis(env, gate[:, :, None] + np.arange(-15, 16), 2).max(2)
    loss = np.clip(1 - amp / np.median(amp[frame]), 0, 1)
    info = dict(positions=[r, c], delay=delay, frame_kept=float(keep.mean()))
    return loss, dict(info, frame_loss_99=float(np.percentile(loss[frame], 99)))


def turn(m, k, mirror):
    m = np.rot90(m, k)
    return m[:, ::-1] if mirror else m


def shrink(m, mm):
    """An outline at half resolution, moved to the common 0.25 mm grid."""
    return zoom(gaussian_filter(m.astype("f4"), 4), 2 * mm / FINE, order=1) > 0.5


def place(u, m, reach=12):
    """Best shift of the X-ray view over the ultrasound map: overlap counted inside the view only."""
    size = [a + b for a, b in zip(u.shape, m.shape)]
    f = np.fft.rfft2(u, size)
    slide = lambda q: np.fft.irfft2(f * np.conj(np.fft.rfft2(q, size)), size)
    both, inside = slide(m.astype(float)), slide(np.ones(m.shape))
    score = both / np.maximum(inside + m.sum() - both, 1)
    ok = np.zeros(size, bool)
    far = [(a - b) / 2 for a, b in zip(u.shape, m.shape)]
    y, x = (np.arange(max(0, int(f - reach / FINE)), int(f + reach / FINE) + 1) for f in far)
    y, x = y[y <= u.shape[0] - m.shape[0]], x[x <= u.shape[1] - m.shape[1]]
    ok[np.ix_(y, x)] = True
    i = np.unravel_index(np.where(ok, score, -1).argmax(), size)
    return float(score[i]), i


def align(loss, masks, mm):
    """One of eight orientations per panel, then the best shift at every scale."""
    u = zoom(loss, STEP / FINE, order=1)
    u = binary_fill_holes(u > 0.5).astype(float)
    fit = {}
    for k, mirror in itertools.product(range(4), (0, 1)):
        m = turn(masks["truth"], k, mirror)
        fit[k, mirror] = [place(u, shrink(m, s * mm)) for s in SCALES]
    ranked = sorted(fit, key=lambda q: -np.mean([v[0] for v in fit[q]]))
    k, mirror = ranked[0]
    maps = []
    for s, (_, (a, b)) in zip(SCALES, fit[ranked[0]]):
        truth = {n: shrink(turn(m, k, mirror), s * mm) for n, m in masks.items()}
        maps.append(dict(truth, corner=np.array([a, b]) * FINE))
    means = [float(np.mean([v[0] for v in fit[q]])) for q in ranked[:2]]
    info = dict(turn=90 * k, mirror=mirror, overlap=means[0], next_best=means[1])
    return maps, dict(info, by_scale=[v[0] for v in fit[ranked[0]]])


def view_cells(shape, mm):
    """Largest allowed cell for one X-ray view at the smallest scale, or None."""
    side = min(shape) * 2 * mm * min(SCALES)
    return next((c for c in CELLS if 16 * c + 1 <= side), None)


def cut_window(loss, view, i, j, cell):
    """Echo at the 256 cell centers, and three versions of the damage, for one window."""
    k = round(cell / FINE)
    mm = (np.arange(16) + 0.5) * cell - FINE / 2  # cell centers, from the first 0.25 mm point
    at = [(view["corner"][q] + o * FINE + mm) / STEP for q, o in ((0, i), (1, j))]
    e = map_coordinates(loss, np.meshgrid(*at, indexing="ij"), order=1, mode="nearest")
    part = lambda m: m[i : i + 16 * k, j : j + 16 * k].reshape(16, k, 16, k).mean((1, 3)) >= 0.5
    return e, np.array([part(view[n]) for n in CUTS])


def positions(view, cell):
    """How many window positions hold 3 to 230 damaged cells."""
    k = round(cell / FINE)
    h, w = (s - 16 * k + 1 for s in view["truth"].shape)
    spots = itertools.product(range(0, h), range(0, w))
    count = lambda i, j: (
        view["truth"][i : i + 16 * k, j : j + 16 * k].reshape(16, k, 16, k).mean((1, 3)) >= 0.5
    ).sum()
    return sum(3 <= count(i, j) <= 230 for i, j in spots)


def windows(panels, scale, cell, count=40, seed=31):
    """Random windows at any 0.25 mm offset, with the cue conditions of the locked protocol."""
    rng = np.random.default_rng(seed)
    k = round(cell / FINE)
    E, Y, O, who = [], [], [], []
    for name, p in panels.items():
        view = p["views"][scale]
        h, w = (s - 16 * k + 1 for s in view["truth"].shape)
        for mode in CUES + ("Clean",):
            got = 0
            for _ in range(20000 if mode != "Clean" else 2000):
                if got == count:
                    break
                e, y = cut_window(p["loss"], view, rng.integers(h), rng.integers(w), cell)
                flip = tuple(slice(None, None, rng.choice([-1, 1])) for _ in range(2))
                e, y = e[flip].ravel(), y[(slice(None), *flip)].reshape(3, 256)
                n = y[0].sum()
                if (y.any() or (e > 0.5).any()) if mode == "Clean" else not 3 <= n <= 230:
                    continue
                ctr = rng.uniform(2, 13, 2)
                if mode != "Clean":
                    q = xy[y[0]]
                    ctr = q[np.abs(q - np.median(q, 0)).sum(1).argmin()]
                if mode == "Aligned":
                    ctr = ctr + rng.normal(0, 0.9, 2)
                if mode == "Misleading":
                    ctr = np.where(ctr > 7.5, 3, 12)
                o = np.exp(-((xy - ctr) ** 2).sum(1) / 10) * (mode != "Hidden")
                E.append(e)
                Y.append(y)
                O.append(np.clip(o + rng.normal(0.1, 0.13, 256), 0, 1))
                who.append((name, mode))
                got += 1
            require(got == count or mode == "Clean", (name, mode, got))
    return np.array(E), np.array(Y).transpose(1, 0, 2), np.array(O), who


def score_scale(panels, scale, cell):
    """Every frozen strategy at one X-ray scale."""
    S = json.loads(Path("results/ussettings.json").read_text())
    names = list(panels)
    E, Y, O, who = windows(panels, scale, cell)
    clean = np.array([m == "Clean" for _, m in who])
    out = dict(complete_scan=table(iou(E > 0.5, Y[0]), who, names).mean(1).tolist(), strategies={})
    per = {}
    for k in KINDS:
        out["strategies"][k] = {}
        for n in (12, 24, 48):
            path = run(E, O, k, S[k], n)
            m = mapped(E, path, S["mapper"])
            t = [table(iou(m, y), who, names).mean(1) for y in Y]
            hit = np.take_along_axis(Y[0], path, 1).any(1).astype(float)
            r = dict(zip(CUTS, (v.tolist() for v in t)))
            r["found"] = float(table(hit, who, names).mean())
            r["clean_alarm"] = float(m[clean].any(1).mean()) if clean.any() else None
            out["strategies"][k][n] = r
            if n == 24:
                per[k] = t[0]
    out["edge_minus"] = {k: gap(per["Boundary"], per[k]) for k in KINDS if k != "Boundary"}
    d = per["Boundary"] - per["Grid"]
    out["edge_minus"]["Grid"]["p"] = travel.sign_flip(d.tolist())
    # Secondary: the travel-aware search with its locked penalty and budget, counted in cells.
    path = travel.edge_path(E, S["Boundary"], 0.03)
    stop = travel.readings(path, 10, 368)
    v = travel.overlap(E, Y[0], path, [stop], S["mapper"])[0]
    out["travel_aware_minus_grid"] = gap(table(v, who, names).mean(1), per["Grid"])
    out["clean_windows"] = int(clean.sum())
    return out


def verdict(scales, count):
    """Confirmed only if the locked rule holds at every X-ray scale, with all five panels."""
    g = [s["edge_minus"]["Grid"] for s in scales]
    return bool(count == len(TEST) and all(q["ci"][0] > 0 and q["wins"] >= count - 1 for q in g))


def frozen():
    for f, h in FROZEN.items():
        require(sha(f) == h, f + " changed after the protocol was locked")


def prepare(folder, panel, unit):
    files = archives(folder, panel)
    masks, ct = read_ct(files["ct"], unit)
    loss, ut = read_ut(files["ut"])
    views, fit = align(loss, masks, ct["mm"])
    sizes = {k: [p.name, p.stat().st_size] for k, p in files.items()}
    return dict(
        loss=loss,
        views=views,
        shape=masks["truth"].shape,
        info=dict(files=sizes, ct=ct, ut=ut, fit=fit),
    )


def scale_notes(raw):
    """Lines of a small project or header file that could state the X-ray scale."""
    lines = re.split(r"[\r\n]+|(?<=>)", raw.decode("latin1"))
    wanted = re.compile(r"voxel|resol|spacing|pixel|sampl|magnif|distance|\bmm\b", re.I)
    return [q.strip()[:300] for q in lines if wanted.search(q) and q.isprintable()][:60]


def inventory(folder):
    """What the archives contain. No image is decoded and no waveform is shown."""
    import h5py

    out = {}
    for panel, page in PAGES.items():
        for path in sorted(Path(folder).glob(f"*{page}*.tar")):
            row = dict(panel=panel, bytes=path.stat().st_size, series={}, other=[])
            for k, v in stacks(path).items():
                size, mode, tags = picture_size(path, next(iter(v.values())))
                row["series"][k] = dict(
                    count=len(v), first=min(v), last=max(v), size=size, mode=mode, tags=tags
                )
            with tarfile.open(path) as t:
                for m in t:
                    if re.search(r"\.(mat|vgl|hdr|txt|xml|vgi)$", m.name, re.I):
                        row["other"].append([m.name, m.size])
                        if panel == OPENED and m.size < 5e7 and not m.name.lower().endswith(".mat"):
                            row["other"][-1].append(scale_notes(t.extractfile(m).read()))
                    if m.name.lower().endswith(".mat"):
                        try:
                            f = h5py.File(io.BytesIO(t.extractfile(m).read()), "r")
                        except OSError:
                            row["other"][-1].append("older MATLAB format")
                            continue
                        small = lambda q: np.ravel(q[()])[:6].tolist() if q.size <= 6 else None
                        f.visititems(
                            lambda n, q: (
                                row["other"].append([n, list(q.shape), small(q)])
                                if hasattr(q, "shape") and q.dtype.kind in "iuf"
                                else None
                            )
                        )
            out[path.name] = row
            print(path.name, panel, len(row["series"]), "image series")
    Path("results/xray_inventory.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print("Wrote results/xray_inventory.json")


def rehearse(folder):
    """The opened panel, to prove that the files are read correctly. No strategy is run."""
    p = prepare(folder, OPENED, None)
    known = json.loads(Path("results/xray_match.json").read_text())
    i = p["info"]
    out = dict(program=sha(__file__), info=i, cell=view_cells(p["shape"], i["ct"]["mm"]))
    mm = [s * i["ct"]["mm"] for s in SCALES]
    share = known["ct_area"] / (known["view_mm"][0] * known["view_mm"][1])
    out["checks"] = dict(
        known_scale_in_range=mm[0] <= known["scale_mm"] <= mm[-1],
        damaged_share_close=abs(i["ct"]["share"] - share) < 0.05,
        outlines_overlap=max(i["fit"]["by_scale"]) > 0.8,
        window_fits=out["cell"] is not None,
        undamaged_frame_quiet=i["ut"]["frame_loss_99"] < 0.5,
    )
    REHEARSAL.write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps(out, indent=1, default=float))
    print("REHEARSAL", "PASSED" if all(out["checks"].values()) else "FAILED: do not run the test")


def test(folder):
    """The five test panels. Nothing about damage or scores is shown until all are scored."""
    require(not OUT.exists(), "These panels have already been scored")
    require(not STARTED.exists(), "previous attempt requires documented review")
    frozen()
    require(REHEARSAL.exists(), "rehearse on TC-24-31-1 first")
    ready = json.loads(REHEARSAL.read_text())
    require(ready["program"] == sha(__file__), "the program changed after the rehearsal")
    expected = {
        "known_scale_in_range",
        "damaged_share_close",
        "outlines_overlap",
        "window_fits",
        "undamaged_frame_quiet",
    }
    checks = ready.get("checks", {})
    require(
        checks.keys() == expected and all(v is True for v in checks.values()),
        "the rehearsal did not pass",
    )
    rules = "protocols/XRAY_AMENDMENT.md"
    listed = Path("protocols/fingerprints.txt").read_text(encoding="utf-8")
    locked = "protocols/locked/xray_blind.py"
    require(sha(__file__) == sha(locked), "program differs from lock")
    for f in (
        rules,
        locked,
        "src/ultrasound.py",
        "src/xray.py",
        "src/travel.py",
        REHEARSAL.as_posix(),
    ):
        require(
            any(
                line.split()[:1] == [sha(f)] and line.split()[-1] == f
                for line in listed.splitlines()
            ),
            f + " is not the locked version",
        )
    for p in TEST:  # every file is there and every stack is unambiguous, before anything is read
        pick_stack(archives(folder, p)["ct"])
    begun = dict(time=time.strftime("%Y-%m-%d %H:%M %z"), program=sha(__file__), rules=sha(rules))
    begun["libraries"] = {f: sha(f) for f in ("src/ultrasound.py", "src/xray.py", "src/travel.py")}
    with STARTED.open("x") as log:
        log.write(json.dumps([begun], indent=1) + "\n")
    panels = {}
    for p in TEST:
        print("reading", p, flush=True)
        panels[p] = prepare(folder, p, ready["info"]["ct"]["contrast"])
    cells = [view_cells(p["shape"], p["info"]["ct"]["mm"]) for p in panels.values()]
    require(None not in cells, "an X-ray view is too small for the smallest window")
    finish(panels, min(cells), begun)


def finish(panels, cell, begun):
    """Drop panels without an edge to find, score, and save the maps with the scores."""
    spots = {n: [positions(v, cell) for v in p["views"]] for n, p in panels.items()}
    kept = {n: p for n, p in panels.items() if min(spots[n]) >= 20}
    out = dict(begun, cell_mm=cell, positions=spots, panels=list(kept), scales={})
    out["dropped"] = [n for n in panels if n not in kept]
    out["info"] = {n: p["info"] for n, p in panels.items()}
    if len(kept) > 1:
        for i, s in enumerate(SCALES):
            out["scales"][str(s)] = score_scale(kept, i, cell)
    out["confirmed"] = verdict(list(out["scales"].values()), len(kept))
    arrays = {}
    for n, p in panels.items():
        arrays[n + "|loss"] = p["loss"].astype("f4")
        for s, v in zip(SCALES, p["views"]):
            arrays.update({f"{n}|{s}|{k}": a for k, a in v.items()})
    np.savez_compressed("data/xrayblind.npz", **arrays)
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n")
    for s, r in out["scales"].items():
        g = r["edge_minus"]["Grid"]
        print(
            f"scale x{s}: edge minus grid {g['mean']:+.3f} ({g['ci'][0]:+.3f} to {g['ci'][1]:+.3f}), wins {g['wins']} of {g['panels']}"
        )
    print("CONFIRMED" if out["confirmed"] else "NOT CONFIRMED")
    return out


if __name__ == "__main__":
    dict(inventory=inventory, rehearse=rehearse, run=test)[sys.argv[1]](sys.argv[2])
