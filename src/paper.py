"""Write paper/manuscript.html from saved results. Print it to PDF from a browser.

python src/paper.py work_folder            work_folder holds the figure crops from demo.py
"""

import base64
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

from assemble import false_views, net_choice, read
from ultrasound import mapped
from xray import gap


def tally(name, file):
    """Saved [tp, fp, fn] of one image."""
    r = next(
        r for r in csv.DictReader(open(file)) if r["condition"] == "Original" and r["image"] == name
    )
    return [int(r[k]) for k in ("tp", "fp", "fn")]


CTEXT = "Partly. Overlap on the new product rose from {0} to {1}, while the original product fell from {2} to {3}. Two of three runs scored best on validation at the last epoch, so a longer schedule or a larger network might do better. The next page tries a larger network on the new product alone, using test images that are no longer fresh. The app keeps the frozen single-product model."


def scan_figure(sc):
    """Cue, two damage maps and the reference for one coupon."""
    import io

    from PIL import Image, ImageDraw

    k = next(
        i
        for i, d in enumerate(sc["demos"])
        if d["coupon"] == "3.2mm 12J" and d["cue"] == "Misleading"
    )
    d = sc["demos"][k]
    e = np.array(d["e"])

    def draw(color, path=()):
        """One 16 x 16 map as a base64 PNG."""
        im = Image.new("RGB", (320, 320))
        g = ImageDraw.Draw(im)
        for i in range(256):
            g.rectangle(
                [i % 16 * 20, i // 16 * 20, i % 16 * 20 + 18, i // 16 * 20 + 18], fill=color(i)
            )
        for i in path:
            x, y = i % 16 * 20 + 9, i // 16 * 20 + 9
            g.ellipse(
                [x - 5, y - 5, x + 5, y + 5],
                fill="white" if e[i] > 0.5 else "#0a1a26",
                outline="white",
            )
        b = io.BytesIO()
        im.save(b, "PNG")
        return base64.b64encode(b.getvalue()).decode()

    def result(kind):
        """Damage map of one strategy after 24 readings."""
        p = sc["paths"][kind][k][:24]
        m = mapped(e[None], np.array([p]), sc["mapper"])[0]
        return draw(lambda i: "#2fae9b" if m[i] else "#142e43", p)

    cue = draw(lambda i: tuple(int(a + b * d["o"][i]) for a, b in ((20, 225), (46, 130), (67, 10))))
    ref = draw(lambda i: "#ff6192" if d["y"][i] == "1" else "#142e43")
    return (
        "<div class=scanfig>"
        + "".join(
            f'<div><img src="data:image/png;base64,{x}"><small>{n}</small></div>'
            for n, x in (
                ("Simulated cue", cue),
                ("Camera-led", result("Camera")),
                ("Edge search", result("Boundary")),
                ("2018 reference", ref),
            )
        )
        + "</div>"
    )


def dent_figure(dn):
    """Predicted against measured damage radius for two models."""
    out = ""
    for s, n in (("Depth", "Dent depth only"), ("Shape, familiar thickness", "Full dent shape")):
        dots = "".join(
            f'<circle cx="{10+11*min(t,20):.1f}" cy="{180-8.5*min(p,20):.1f}" r="3" fill="#168979" fill-opacity=".55"/>'
            for t, p in zip(dn["true"], dn["pred"]["B|" + s]["p"])
        )
        out += f'<div><svg viewBox="0 0 240 200" width="100%"><path d="M10 180H230M10 180V10" stroke="#9db4bd" fill="none"/><path d="M10 180L230 10" stroke="#b36b1c" stroke-dasharray="4 4"/>{dots}<text x="120" y="196" font-size="10" text-anchor="middle" fill="#4a6572">Measured radius</text><text x="16" y="18" font-size="10" fill="#4a6572">Estimated radius</text></svg><small>{n}</small></div>'
    return f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:22px;margin:4px 40px">{out}</div>'


def glass_figure(glass, view, mapper):
    """Three edge-search maps with the traced outline, and the average overlap of every panel."""
    table = glass["strategies"]["simulated"]
    edge, grid = (table[k]["24"]["iou"] for k in ("Boundary", "Grid"))
    order = np.argsort(edge)
    maps = ""
    for k in order[[0, 4, 8]]:
        demo = view["demos"][k]
        path = demo["path"][:24]
        mask = mapped(np.array([demo["e"]]), np.array([path]), mapper)[0]
        squares = "".join(
            f'<rect x="{i%16}" y="{i//16}" width=".94" height=".94" fill="{"#2fae9b" if mask[i] else "#dde8ec"}"/>'
            for i in range(256)
        )
        line = " ".join(f"{x},{y}" for x, y in demo["outline"])
        dots = "".join(
            f'<circle cx="{i%16+.47}" cy="{i//16+.47}" r=".24" fill="{"white" if demo["e"][i] > .5 else "#173440"}" stroke="#173440" stroke-width=".08"/>'
            for i in path
        )
        maps += (
            f'<div><svg viewBox="0 0 16 16" width="100%">{squares}<polygon points="{line}" fill="none" '
            f'stroke="#d6336c" stroke-width=".2"/>{dots}</svg><small>{demo["name"]}, overlap '
            f"{demo['check']['Boundary']:.2f}</small></div>"
        )
    at = lambda v: 38 + 200 * (v - 0.65) / 0.25
    plot = "".join(
        f'<path d="M{at(v):.0f} 6V150" stroke="#dbe5e8"/><text x="{at(v):.0f}" y="163" font-size="9.5" text-anchor="middle" fill="#4a6572">{v:.1f}</text>'
        for v in (0.7, 0.8, 0.9)
    )
    for k, demo in enumerate(view["demos"]):
        y = 14 + 16 * k
        plot += (
            f'<text x="0" y="{y+3.5}" font-size="10" fill="#172e3c">{demo["name"]}</text>'
            f'<path d="M{at(grid[k]):.1f} {y}H{at(edge[k]):.1f}" stroke="#9db4bd" stroke-width="1.5"/>'
            f'<circle cx="{at(grid[k]):.1f}" cy="{y}" r="4" fill="white" stroke="#b36b1c" stroke-width="2"/>'
            f'<circle cx="{at(edge[k]):.1f}" cy="{y}" r="4" fill="#168979" stroke="#168979" stroke-width="2"/>'
        )
    return (
        '<div style="display:grid;grid-template-columns:repeat(3,1fr) 1.75fr;gap:12px;margin:6px 0">'
        f'{maps}<div><svg viewBox="0 0 246 168" width="100%">{plot}</svg></div></div>'
    )


def walk(cells):
    """Distance over a set of grid points when every second row is walked backwards."""
    rows = {}
    for cell in cells:
        rows.setdefault(cell // 16, []).append(cell % 16)
    path = [
        (r, c) for i, (r, line) in enumerate(rows.items()) for c in (line[::-1] if i % 2 else line)
    ]
    return 6.25 * sum(np.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(path, path[1:]))


def weld_figure(base):
    """How well the network and three simple measures rank weld X-rays."""
    out = ""
    names = (
        ("contrast", "Contrast, no AI", "#b36b1c"),
        ("detail", "Fine detail, no AI", "#b36b1c"),
        ("model", "U-Net", "#168979"),
        ("brightness", "Brightness, no AI", "#b36b1c"),
    )
    for k, (key, name, color) in enumerate(names):
        y = 8 + 26 * k
        wide = 900 * (base[key] - 0.5)
        out += (
            f'<text x="0" y="{y+13}" font-size="13" fill="#172e3c">{name}</text>'
            f'<rect x="150" y="{y}" width="{wide:.0f}" height="18" rx="3" fill="{color}"/>'
            f'<text x="{158+wide:.0f}" y="{y+13.5}" font-size="13" font-weight="bold" fill="#172e3c">{base[key]:.3f}</text>'
        )
    out += '<path d="M330 2V112" stroke="#172e3c" stroke-dasharray="4 4"/>'
    for v in (0.5, 0.7, 0.9):
        out += f'<text x="{150+900*(v-.5):.0f}" y="126" font-size="11" text-anchor="middle" fill="#4a6572">{v}</text>'
    return f'<svg viewBox="0 0 690 130" width="100%" style="margin:8px 0 2px">{out}</svg>'


class Values(dict):
    """Placeholder values. Reusing a name is an error, because it would silently change earlier text."""

    def __setitem__(self, key, value):
        assert key not in self, f"placeholder {key} is used twice"
        super().__setitem__(key, value)

    def update(self, **values):
        """Add several values, one at a time so that each name is checked."""
        for key, value in values.items():
            self[key] = value


def main(crops):
    """Fill every placeholder in the template from the saved results."""
    pct = lambda v: f"{100*v:.1f}%"
    pt = lambda v: f"{100*v:+.1f}".replace("-", "−")
    net, forest, seeds, ab = [
        json.loads(read(f"results/{f}.json")) for f in ("unet", "forest", "seeds", "ablation")
    ]
    epoch, cut, _ = net_choice()
    o = net["Original"]

    def runs(kind, cond, k=3):
        """One score for each training seed."""
        return [r["test"][cond][k] for r in seeds["rows"] if r["kind"] == kind]

    mean = lambda *a: float(np.mean(runs(*a)))
    good, hard, tree = (
        tally("kos40/Part5.jpg", "results/unet.csv"),
        tally("kos50/Part4.jpg", "results/unet.csv"),
        tally("kos50/Part4.jpg", "results/forest.csv"),
    )
    of = lambda v: f"{v[0]} of {v[0]+v[2]}"
    names = {
        "Original": "Original",
        "Dim": "Dim · intensity ×0.65",
        "Bright": "Bright · ×1.30, clipped",
        "Blur": "Gaussian blur · σ 1.2 px",
        "Noise": "Gaussian noise · σ 10/255",
        "Tilt": "Rotation · 5 degrees",
        "CrackForest": "CrackForest roads [3]",
    }
    rows = strip = ""
    for c, label in names.items():
        g = seeds["gain"].get(c)
        change = (
            f"{pt(g[0])} ({pt(g[1])} to {pt(g[2])})"
            if g
            else pt(mean("robust", c) - mean("plain", c))
        )
        rows += f"<tr><td>{label}</td><td>{pct(forest[c][3])}</td><td>{pct(mean('plain',c))}</td><td><b>{pct(mean('robust',c))}</b></td><td>{change}</td></tr>\n"
        if c != "CrackForest":
            dots = "".join(
                f'<circle cx="{8+520*v/.8:.1f}" cy="9" r="5" fill="{f}" stroke="{e}" stroke-width="2"/>'
                for kind, f, e in (("plain", "white", "#b36b1c"), ("robust", "#168979", "#168979"))
                for v in runs(kind, c)
            )
            strip += f'<div><span>{c}</span><svg width="536" height="18"><path d="M8 9H528" stroke="#d3e0e4"/>{dots}</svg></div>'
    kind, seed = seeds["pick"]
    g = seeds["gain"]
    review = json.loads(read("results/triage.json"))["test"]
    v = Values(
        net=pct(o[3]),
        prec=pct(o[4]),
        rec=pct(o[5]),
        tp=f"{o[0]:,}",
        fp=f"{o[1]:,}",
        fn=f"{o[2]:,}",
        marked=false_views("unet"),
        clean=review["total"] - review["positive"],
        et=pct(forest["Original"][3]),
        pdim=pct(mean("plain", "Dim")),
        rdim=pct(mean("robust", "Dim")),
        gain=f"{100*(o[3]-forest['Original'][3]):.1f}",
        g0=f"{100*ab['gain_ci'][0]:.1f}",
        g1=f"{100*ab['gain_ci'][1]:.1f}",
        ddim=pt(g["Dim"][0]),
        ddim0=pt(g["Dim"][1]),
        ddim1=pt(g["Dim"][2]),
        dorig=pt(g["Original"][0]),
        dorig0=pt(g["Original"][1]),
        dorig1=pt(g["Original"][2]),
        good=of(good),
        hard=of(hard),
        hardtree=of(tree),
        pick=f"{'lighting' if kind=='robust' else 'plain'} seed {seed}",
        epoch=epoch,
        cut=cut,
        val=pct(seeds["chosen_val"]),
        u0=f"{100*ab['unet_ci'][0]:.1f}",
        u1=f"{100*ab['unet_ci'][1]:.1f}",
        coarse=pct(ab["coarse"][2]),
        fine=pct(ab["fine"][2]),
        rows=rows,
        strip=strip,
        pmin=pct(min(runs("plain", "Original"))),
        pmax=pct(max(runs("plain", "Original"))),
        rmin=pct(min(runs("robust", "Original"))),
        rmax=pct(max(runs("robust", "Original"))),
        pfp=f"{mean('plain','Dim',1):,.0f}",
        rfp=f"{mean('robust','Dim',1):,.0f}",
        ctp=f"{net['CrackForest'][0]:,}",
        call=f"{net['CrackForest'][0]+net['CrackForest'][2]:,}",
    )
    blind, both, sc = [
        json.loads(read(f))
        for f in ("results/blind.json", "results/combined.json", "app/data/scans.json")
    ]
    v["bnet"] = pct(blind["unet"]["iou"])
    sg = lambda x: f"{x:+.3f}".replace("-", "−")
    v["brows"] = "".join(
        f"<tr><td>{n}</td><td>{pct(b['iou'])} ({100*b['ci'][0]:.1f}–{100*b['ci'][1]:.1f}%)</td><td>{pct(b['precision'])}</td><td>{pct(b['recall'])}</td><td>{b['ap']:.3f}</td><td>{b['auroc']:.3f}</td></tr>"
        for n, b in (("U-Net, frozen", blind["unet"]), ("Extra Trees, frozen", blind["trees"]))
    )
    avg = lambda k: float(np.mean([b[k]["iou"] for b in both]))
    each = lambda k: ", ".join(pct(b[k]["iou"]) for b in both)
    v["crows"] = (
        f"<tr><td>KolektorSDD (original product)</td><td>{pct(mean('robust','Original'))}</td><td><b>{pct(avg('ksdd'))}</b></td><td>{each('ksdd')}</td></tr><tr><td>KolektorSDD2 (new product)</td><td>{pct(blind['unet']['iou'])}</td><td><b>{pct(avg('ksdd2'))}</b></td><td>{each('ksdd2')}</td></tr>"
    )
    v["ctext"] = CTEXT.format(
        pct(blind["unet"]["iou"]),
        pct(avg("ksdd2")),
        pct(mean("robust", "Original")),
        pct(avg("ksdd")),
    )
    row = {x["name"]: x for x in sc["table"]}
    v.update(
        edge=f"{row['Edge search']['mean']:.3f}",
        grid=f"{row['Regular grid']['mean']:.3f}",
        ceil=f"{sc['ceiling']:.3f}",
    )
    v["srows"] = "".join(
        f"<tr><td>{x['name']}</td>"
        + "".join(f"<td>{c:.3f}</td>" for c in x["cue"])
        + f"<td><b>{x['mean']:.3f}</b></td></tr>"
        for x in sorted(sc["table"], key=lambda x: -x["mean"])
    )
    for k, g3 in (
        ("tb", sc["trust"]["Bayesian"]),
        ("tc", sc["trust"]["Camera"]),
        ("te", sc["trust"]["Boundary"]),
        ("eg", sc["edge"]["Grid"]),
    ):
        v[k], v[k + "0"], v[k + "1"] = map(sg, g3[:3])
    dn = json.loads(read("results/dent.json"))
    sh = {"A": "Shape, new thickness", "B": "Shape, familiar thickness"}
    mae = lambda q, s: dn[q]["models"][s]["mae"]
    sm = lambda x: f"{x:+.2f}".replace("-", "−")
    v.update(
        ddev=dn["dev"],
        dtest=dn["test"],
        dshape=f"{mae('B',sh['B']):.2f}",
        ddepth=f"{mae('B','Depth'):.2f}",
        dcut=f"{100*(1-mae('B',sh['B'])/mae('B','Depth')):.0f}",
        dcov=pct(dn["B"]["models"][sh["B"]]["coverage"]),
        dup=f"{dn['B']['models'][sh['B']]['upper_mean']:.1f}",
        dtrue=f"{dn['radius'][0]:.1f}",
        dscatter=dent_figure(dn),
        drows="".join(
            f"<tr><td>{n}</td><td>{mae(q,'No dent'):.2f}</td><td>{mae(q,'Depth'):.2f}</td><td><b>{mae(q,sh[q]):.2f}</b></td><td>{sm(g[0])} ({sm(g[1])} to {sm(g[2])})</td></tr>"
            for q, n in (("B", "Familiar thickness, new layup"), ("A", "New thickness"))
            for g in [dn[q]["shape_minus_depth"]]
        ),
    )
    pn = json.loads(read("results/panel.json"))
    g = pn["edge_minus"]["Grid"]
    v.update(
        pnwins=g["wins"],
        pnn=g["panels"],
        png=sg(g["mean"]),
        png0=sg(g["ci"][0]),
        png1=sg(g["ci"][1]),
        panelfig="data:image/png;base64,"
        + base64.b64encode((Path(crops) / "panelfig.png").read_bytes()).decode(),
    )
    cell = (
        lambda i: f"<td>{i['Grid']:.3f}</td><td>{i['Boundary']:.3f}</td><td>{i['Trust']:.3f}</td>"
    )
    v["pnrows"] = (
        "".join(
            f"<tr><td>{k}</td><td>{x['area']:.0f} mm²</td>{cell(x['iou'])}<td>{x['complete']:.3f}</td></tr>"
            for k, x in pn["sites"].items()
            if k != "D6_D7"
        )
        + f"<tr class=best><td>Average</td><td></td>{cell(pn['mean'])}<td></td></tr>"
    )
    x = json.loads(read("results/xray_match.json"))
    v.update(
        xiou=f"{x['iou']:.2f}",
        xl=f"{x['iou_loose']:.2f}",
        xs=f"{x['iou_strict']:.2f}",
        xct=x["ct_area"],
        xut=x["ut_area"],
        xsc=f"{x['scale_mm']:.4f}",
        x14=f"{x['iou_by_scale']['0.014']:.2f}",
        xrayfig="data:image/png;base64,"
        + base64.b64encode(Path("figures/xray_match.png").read_bytes()).decode(),
    )
    fx = json.loads(read("results/structure.json"))
    q = fx["strategies"]["edge_minus_grid"]
    v.update(
        fixfig="data:image/png;base64,"
        + base64.b64encode(Path("figures/structure_fix.png").read_bytes()).decode(),
        fxwins=(
            "eight"
            if fx["seeds"]["edge"]["gain"]["wins"] == 8
            else fx["seeds"]["edge"]["gain"]["wins"]
        ),
        agnew=f"{fx['agreement']['new']['mean']:.2f}",
        agold=f"{fx['agreement']['old']['mean']:.2f}",
        fg=sg(q["mean"]),
        fg0=sg(q["ci"][0]),
        fg1=sg(q["ci"][1]),
        fw=q["wins"],
        fsites=q["panels"],
    )
    # The same comparison with the dropped site D3 added back at its first score.
    maps = [s["iou"] for s in fx["sites"].values() if s.get("iou")]
    maps.append(json.loads(read("results/panel.json"))["sites"]["D3"]["iou"])
    kept = gap(*(np.array([m[k] for m in maps]) for k in ("Boundary", "Grid")))
    v.update(d3=sg(kept["mean"]), d30=sg(kept["ci"][0]), d31=sg(kept["ci"][1]))
    v["fxrows"] = "".join(
        f"<tr><td>{n}</td><td>{x['old'][0]:.3f}</td><td><b>{x['new'][0]:.3f}</b></td><td>{sg(x['gain']['mean'])} ({sg(x['gain']['ci'][0])} to {sg(x['gain']['ci'][1])})</td></tr>"
        for n, x in (
            ("Within 4 mm of a stiffener edge", fx["seeds"]["edge"]),
            ("Flange peeling off the skin", fx["seeds"]["disbond"]),
            ("Open skin or flange", fx["seeds"]["open"]),
        )
    )
    glass, view = (json.loads(read(f)) for f in ("results/glass.json", "app/data/glass.json"))
    table = glass["strategies"]["simulated"]
    level = lambda kind, n: float(np.mean(table[kind][n]["iou"]))
    gain = glass["compare"]["simulated"]
    kinds = (
        ("Edge search", "Boundary"),
        ("Bayesian optimization", "Bayesian"),
        ("Regular grid", "Grid"),
        ("Maximum spacing", "Coverage"),
    )
    v.update(
        glassfig=glass_figure(glass, view, sc["mapper"]),
        gledge=f"{level('Boundary', '24'):.3f}",
        glgrid=f"{level('Grid', '24'):.3f}",
        glrows="".join(
            f"<tr{' class=best' if kind == 'Boundary' else ''}><td>{name}</td>"
            + "".join(f"<td>{level(kind, n):.3f}</td>" for n in ("12", "24", "48"))
            + "</tr>"
            for name, kind in kinds
        ),
        glwins=gain["24"]["wins"],
        glgain=sg(gain["24"]["mean"]),
        glgain0=sg(gain["24"]["low"]),
        glgain1=sg(gain["24"]["high"]),
        glfew=sg(gain["12"]["mean"]),
        glbad=sg(glass["compare"]["one in ten bad"]["24"]["mean"]),
        gltravel=f"{np.mean(table['Boundary']['24']['travel']):,.0f}",
        glwalk24=f"{walk(view['grid']['24']):.0f}",
        glwalk48=f"{walk(view['grid']['48']):.0f}",
        gl48=f"{level('Grid', '48'):.3f}",
    )
    review, trip = (json.loads(read(f"results/{name}.json")) for name in ("review", "travel"))
    locked = trip["cases"][trip["primary"]]["aware_minus_grid"]
    assert not trip["holds"], "the paper says that the travel-aware search missed its rule"
    v.update(
        edgemm=f"{review['travel']['24']['edge_mm']:.0f}",
        gridmm=f"{review['travel']['24']['grid_mm']:.0f}",
        tva=sg(locked["mean"]),
        tvw=f"{locked['wins']} of {locked['panels']}",
        gatestrip=sg(review["calibration"]["strip_only"]["mean"]),
    )
    ready = json.loads(read("results/xray_rehearsal.json"))
    v["rehearsed"] = f"{max(ready['info']['fit']['by_scale']):.2f}"
    weld, base, films = (
        json.loads(read(f"results/{name}.json")) for name in ("radiograph", "xray_baseline", "weld")
    )
    v.update(
        wfilms=films["films"],
        wlead0=sg(films["contrast_minus_top"][0]),
        wlead1=sg(films["contrast_minus_top"][1]),
    )
    (clean, false), (_, caught) = weld["confusion"]
    v.update(
        weldfig=weld_figure(base),
        wn=f"{weld['n']:,}",
        wauc=f"{weld['auc']:.3f}",
        wcontrast=f"{base['contrast']:.3f}",
        wrows="".join(
            f"<tr><td>{name}</td><td>{n}</td><td>{auc:.3f}</td></tr>"
            for name, (n, auc) in weld["groups"].items()
        ),
        wtp=caught,
        wpos=f"{weld['positives']:,}",
        wfp="none" if false == 0 else false,
        wneg=clean + false,
    )
    v["newproduct"] = (
        '<img src="data:image/png;base64,'
        + base64.b64encode((Path(crops) / "newproduct.png").read_bytes()).decode()
        + '">'
    )
    v["scans"] = scan_figure(sc)
    runs3 = json.loads(read("results/benchmark.json"))
    pre = [r for r in runs3 if r["name"].startswith("pretrained")]
    scratch = next(r for r in runs3 if r["name"].startswith("scratch"))
    bavg = lambda key: float(np.mean([r[key] for r in pre]))
    b2 = lambda key: float(np.mean([b["ksdd2"][key] for b in both]))
    band = lambda ci: f"{100*ci[0]:.1f}–{100*ci[1]:.1f}%"
    line = lambda name, r: (
        f"<tr><td>{name}</td><td>{pct(r['ap'])} ({band(r['ap_ci'])})</td><td>{pct(r['iou'])}</td>"
        f"<td>{r['missed']}</td><td>{r['false_alarms']}</td></tr>"
    )
    v.update(
        bap=pct(bavg("ap")),
        biou=pct(bavg("iou")),
        bmiss=f"{bavg('missed'):.0f}",
        bfalse=f"{bavg('false_alarms'):.0f}",
        bmin=pct(min(r["ap"] for r in pre)),
        bmax=pct(max(r["ap"] for r in pre)),
        bscratch=pct(scratch["ap"]),
        bscratchiou=pct(scratch["iou"]),
        bseeds="".join(line(f"Pretrained, seed {r['name'].split('-')[1]}", r) for r in pre)
        + line("Random start, seed 38", scratch),
        bsmall=f"<tr><td>Small U-Net from page 4</td><td>{pct(b2('ap'))}</td><td>{pct(b2('iou'))}</td><td></td><td></td></tr>",
        benchfig="data:image/png;base64,"
        + base64.b64encode(Path("figures/benchmark.png").read_bytes()).decode(),
    )
    s = read("paper/paper_template.html").replace(
        "[[benchpage]]", read("paper/benchmark_page.html")
    )
    for i in range(2):
        s = s.replace(
            f"[[crops{i}]]",
            "<figure>"
            + "".join(
                '<div><img src="data:image/png;base64,'
                + base64.b64encode((Path(crops) / f"crop{i}{j}.png").read_bytes()).decode()
                + '"><small>'
                + n
                + "</small></div>"
                for j, n in enumerate(["Photograph", "Extra Trees", "U-Net", "Reference"])
            )
            + "</figure>",
        )
    for k, x in v.items():
        assert f"[[{k}]]" in s, k
        s = s.replace(f"[[{k}]]", str(x))
    assert "[[" not in s, s[s.index("[[") :][:40]
    # Number the pages in the order they appear.
    slot = r"<footer>\d\d &nbsp; / &nbsp; \d\d"
    pages = len(re.findall(slot, s))
    number = iter(range(1, pages + 1))
    s = re.sub(slot, lambda _: f"<footer>{next(number):02} &nbsp; / &nbsp; {pages}", s)
    Path("paper/manuscript.html").write_text(s, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
