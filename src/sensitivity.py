"""Audit previously saved coupon scores without rescoring a single specimen."""

import csv
import json
from pathlib import Path
from statistics import mean

SOURCES = {
    "4405277": "WP2, development and evaluation coupons",
    "4405106": "WP7, stiffened panel including revisited sites",
}


def eligibility(identifier):
    """A negative screen never establishes independence."""
    value = identifier.strip().lower().rstrip("/")
    for record, reason in SOURCES.items():
        if value == record or value.endswith(("/" + record, "zenodo." + record)):
            return "REUSED: " + reason
    return "UNVERIFIED: check specimen identity, aliases, acquisition and prior exposure"


def comparisons(data):
    coupons = data["coupons"]
    if len(coupons) != 6 or len(set(coupons)) != 6:
        raise ValueError("Expected six distinct test coupons")
    strategies = data["strategies"]
    for budget in ["12", "24", "48"]:
        for cue, index in [("All", None), ("Aligned", 0), ("Hidden", 1), ("Misleading", 2)]:
            values = {}
            for name, scores in strategies.items():
                matrix = scores[budget]["iou"]
                if len(matrix) != 6 or any(
                    len(row) != 3 or not all(0 <= n <= 1 for n in row) for row in matrix
                ):
                    raise ValueError("Invalid coupon matrix")
                values[name] = [mean(row) if index is None else row[index] for row in matrix]
            for name, baseline in values.items():
                if name == "Boundary":
                    continue
                delta = [a - b for a, b in zip(values["Boundary"], baseline, strict=True)]
                without = [mean(delta[:i] + delta[i + 1 :]) for i in range(len(delta))]
                yield {
                    "budget": budget,
                    "cue": cue,
                    "baseline": name,
                    "edge_minus_baseline": mean(delta),
                    "wins": sum(x > 0 for x in delta),
                    "min_leave_one_out": min(without),
                    "max_leave_one_out": max(without),
                }


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        for arg in sys.argv[1:]:
            print(arg, eligibility(arg))
    else:
        rows = list(comparisons(json.loads(Path("results/ultrasound.json").read_text())))
        with Path("results/sensitivity.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
