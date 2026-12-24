"""Build ARGUS.html, one offline file, from the pages and scripts in app/ and the saved results.

python src/assemble.py
"""

import base64
import csv
import json
import re
from pathlib import Path

PANELS = ["air", "home", "scan", "dent", "vision", "xray", "sim", "lab"]
SCRIPTS = [  # in loading order: helpers, models, then one or more scripts for each tab
    "shared.js",
    "tabs.js",
    "forest.js",
    "network.js",
    "simulator.js",
    "lab_ui.js",
    "vision_ui.js",
    "explain_ui.js",
    "results_ui.js",
    "scan_ui.js",
    "glass_ui.js",
    "audit.js",
    "dent_ui.js",
    "xray_ui.js",
    "home_ui.js",
    "airframe.js",
    "hologram.js",
    "stage_ui.js",
    "ask.js",
    "start.js",
]
STORES = ["trees", "neural", "kernels"]  # large data, unpacked when first used


def read(path):
    """Text of a file, without the byte-order mark some editors add."""
    return Path(path).read_text(encoding="utf-8-sig")


def result(name):
    """One saved result."""
    return json.loads(read(f"results/{name}.json"))


def large(name):
    """The value of a data file that holds `const name=value;`."""
    return json.loads(read(f"app/data/{name}.js").split("=", 1)[1].rstrip().removesuffix(";"))


def net_choice():
    """Epoch, cutoff and validation IoU of the saved U-Net checkpoint."""
    return max(result("epochs"), key=lambda x: x[2])


def false_views(model):
    """Clean test photographs on which a model marks at least one pixel."""
    with open(f"results/{model}.csv") as file:
        views = [r for r in csv.DictReader(file) if r["condition"] == "Original"]
    clean = [r for r in views if int(r["tp"]) + int(r["fn"]) == 0]
    return sum(int(r["fp"]) > 0 for r in clean)


def constants():
    """Saved results that the page needs, by the name its scripts use."""
    epoch, cut, _ = net_choice()
    seeds = result("seeds")
    bench = dict(
        epoch=epoch,
        cut=cut,
        val=seeds["chosen_val"],
        seeds=seeds,
        forest=result("forest"),
        blind=result("blind"),
        both=result("combined"),
        net=result("unet"),
        falseViews={model: false_views(model) for model in ("forest", "unet")},
    )
    with open("results/time_budget.csv", newline="") as f:
        scenario = list(csv.DictReader(f))
    vision, marks = large("gallery"), large("neural")
    photos = {name: photo for name, photo, *_ in vision.pop("gallery")}
    samples = re.findall(r'sample: "(.+?)"', read("app/airframe.js"))
    return {
        "xrResult": json.dumps(result("radiograph")),
        "xrScores": json.dumps(result("review_curve")),
        "xrBase": json.dumps(result("xray_baseline")),
        "glassTest": json.dumps(result("glass")),
        "glassView": read("app/data/glass.json"),
        "travel": json.dumps(result("distance")),
        "travelTest": json.dumps(travel_cases()),
        "xrFilms": json.dumps(result("weld")),
        "visionResults": json.dumps(vision),
        "zonePhotos": json.dumps({name: [photos[name], marks[name]] for name in samples}),
        "timeScenarios": json.dumps(scenario),
        "data": json.dumps(result("results")),
        "bench": json.dumps(bench),
        "triage": json.dumps(result("triage")["test"]),
        "couponAudit": json.dumps(result("ultrasound")),
        "scans": read("app/data/scans.json"),
        "dents": read("app/data/dents.json"),
        "panelTest": json.dumps(result("panel")),
        "structTest": json.dumps(result("structure")),
        "published": json.dumps(result("benchmark")),
    }


def travel_cases():
    """The travel-aware search against the best grid, for the budget table. Locked case first."""
    saved = result("travel")
    keep = ("aware", "plain", "grid")
    cases = [
        dict(
            cost=int(name.split("|")[0]),
            budget=c["budget"],
            gain=c["aware_minus_grid"],
            locked=name == saved["primary"],
            **{k: c[k]["mean"] for k in keep},
        )
        for name, c in saved["cases"].items()
    ]
    return dict(holds=saved["holds"], cases=sorted(cases, key=lambda c: not c["locked"]))


def stores():
    """Photographs and model weights as inert text, so that the page opens quickly."""
    values = {name: large(name) for name in STORES} | {"gallery": large("gallery")["gallery"]}
    tag = '<script type="application/json" id="store-{}">{}</script>'
    return "\n".join(
        tag.format(name, json.dumps(value, separators=(",", ":")).replace("<", "\\u003c"))
        for name, value in values.items()
    )


def assemble():
    """Fill the template and write ARGUS.html."""
    figure = base64.b64encode(Path("figures/structure_fix.png").read_bytes()).decode()
    panels = "".join(read(f"app/{name}_panel.html") for name in PANELS)
    script = [f"const {name}={value};" for name, value in constants().items()]
    script += [read(f"app/{name}") for name in SCRIPTS]
    page = read("app/template.html")
    for name, text in (
        ("style", read("app/style.css")),
        ("stores", stores()),
        ("panels", panels.replace("[[fixmap]]", "data:image/png;base64," + figure)),
        ("script", "\n".join(script)),
    ):
        assert page.count("{{" + name + "}}") == 1, name
        page = page.replace("{{" + name + "}}", text)
    Path("ARGUS.html").write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    assemble()
