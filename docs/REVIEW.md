# Travel, time and sensitivity

This analysis was added in release 10, after the coupon study had been scored. It changes no result.

## Does one coupon explain the lead?

In the app, open **Ultrasound**. Compare the two strategies at 24 positions, then scroll to **Does one coupon explain the lead?** Try Grid, Bayesian and Trust without changing the budget. The downloaded CSV contains each coupon's paired difference and the mean for the other five. The chart uses the frozen results. The displayed example maps are a small gallery and cannot reproduce the full study by themselves.

The engineering question is whether adaptive sampling gives a sufficiently better outline to justify the extra motion it requires. The experiment supports an overlap gain on six flat coupons. It cannot determine whether a real inspection would finish sooner.

| Comparator at 24 positions | Mean edge advantage, IoU | Coupons won | Range after omitting one coupon |
|---|---:|---:|---:|
| Regular grid | +0.1019 | 6/6 | +0.0848 to +0.1130 |
| Maximum spacing | +0.0832 | 6/6 | +0.0535 to +0.0938 |
| Bayesian | +0.0280 | 6/6 | +0.0234 to +0.0327 |
| Trust | +0.0065 | 4/6 | +0.0033 to +0.0128 |

Each coupon contributes equally after averaging the three simulated surface conditions and 40 windows per condition. Windows from the same physical coupon are related. The omission range measures sensitivity, not statistical confidence. These are retrospective comparisons. The original primary question concerned Trust, which did not win. The initial stiffened-panel result remained inconclusive. See [all 72 comparisons](../results/sensitivity.csv) and the [original protocol](../protocols/ULTRASOUND_TEST.md).

## What did 24 positions cost?

[Travel calculations](../src/distance.py) replay the saved study settings and the original seed. For each sequence sum the Euclidean distances between consecutive displayed cell centers at 2 mm spacing. For the regular 4 by 6 grid reverse alternate rows without changing the set of points. The grid in the interactive player uses row order, which includes return trips. The efficient alternating baseline is the one used below.

| Route | Mean distance on the replay grid |
|---|---:|
| Alternating grid | 128.0 mm |
| Trust | 329.1 mm |
| Edge search | 382.1 mm |

Across the 720 damage-containing windows the edge route traveled about 2.99 times as far as the alternating grid. Start position, approach, acceleration, settling, coupling and acquisition time are excluded. Random spatial wrapping means the displayed path is not a physical trajectory on the coupon. A robot study needs a continuous physical region, speed limits, a defined start and end, and measured elapsed time at equal quality.

The exact batch order matters because the frozen algorithm generates random tie-breaks. Keeping clean windows in the batch, then filtering to damaged windows, gives 382.1 mm. Removing clean windows before route generation changes tie-breaks and yields a slightly different estimate. On the 240 clean replay windows, the edge route averaged 484.7 mm.

## Does the lead survive an equal deadline?

This is a post hoc simulation. We chose illustrative settings, not hardware specifications. Each method starts at its first point. At 50 mm/s and a delay of d seconds per reading, the alternating grid finishes after 128/50 + 24d seconds. For the edge route we count only the prefix of up to 24 readings completed by that deadline, including the first dwell. The unchanged mapper sees just that prefix. The reference is used only to score the output. No strategy is retuned. The same 720 damaged windows are grouped by coupon as above.

| Delay per point | Deadline | Mean edge readings | Edge IoU | Grid IoU | Coupons favoring edge |
|---|---:|---:|---:|---:|---:|
| 0.00 s | 2.56 s | 9.14 | 0.470 | 0.587 | 0/6 |
| 0.10 s | 4.96 s | 12.24 | 0.560 | 0.587 | 1/6 |
| 0.25 s | 8.56 s | 14.99 | 0.616 | 0.587 | 6/6 |
| 1.00 s | 26.56 s | 19.67 | 0.667 | 0.587 | 6/6 |

At low dwell the edge route loses time moving. At higher dwell, reducing the number of readings matters more. The reversal motivates measuring both travel and dwell in a physical pilot. It does not establish a universal crossover time. [All eight scenarios](../results/time_budget.csv).

## What if the search counts its own travel?

I added a travel penalty to edge search, tuned it on the three development coupons and locked a pass rule first in [TRAVEL_TEST.md](../protocols/TRAVEL_TEST.md). With the budget of a 24-point grid it gained +0.044 but won on only four of six coupons, and the rule needed five. **It did not pass.** All ten budgets are in [RESULTS.md](RESULTS.md#what-a-skeptical-reviewer-would-ask).

## Why the older records cannot give a fresh test

ARGUS 12 added a new test on a dataset nobody here had opened, the [glass-fiber panels](RESULTS.md). The records below had been used before.

A review of the project identified prior use of both candidate records. The WP2 record [4405277](https://doi.org/10.5281/zenodo.4405277) supplied development and test coupons. WP7 [4405106](https://doi.org/10.5281/zenodo.4405106) supplied the stiffened panel and repeat scans. Reprocessing a waveform, changing the crop or changing orientation does not create a new specimen. The first [X-ray rules](../protocols/XRAY_TEST.md) required six panels and 32 mm windows, and the opened panel is only about 31 mm wide. A dated [amendment](../protocols/XRAY_AMENDMENT.md) keeps that panel for rehearsal and locks smaller windows for the five panels nobody here has opened. The single inspected example is not a new confirmation.

The input to the planner is a *calibrated map*. The full waveform collection determines the echo gate in backwall(), a reference strip sets the loss scale, and complete maps support alignment. The policy only queries selected cells, but preparing those cells used more information. The 2018 reference is also ultrasound. Evidence from this study cannot establish end-to-end performance from 24 raw waveforms, a calibrated probability of damage or aircraft fitness for service.

## Reproduce the additions

From the project directory after installing the documented dependencies, run

    python src/sensitivity.py
    python src/sensitivity.py 10.5281/zenodo.4405277 10.5281/zenodo.4405106
    python src/distance.py
    python src/time_budget.py
    python src/assemble.py
    python -m pytest -q

The source check flags these two records only. Any other identifier is unverified. Review aliases, specimen IDs, earlier exposures and the reference method manually before opening a candidate. Travel and sensitivity rebuild from existing inputs without overwriting the original study's scores. Browser tests now run one page at a time after simultaneous launches sometimes closed a page before it reported.

## Next independent study

1. Obtain written clearance for new teaching specimens, with stable IDs and an independent damage reference. Keep sponsored files within approved systems.
2. Before seeing test maps, lock the primary comparator, acquisition budget, calibration procedure and exclusions. Measure the gate on a separate reference specimen. Count any extra calibration readings.
3. In continuous physical coordinates, compare edge search with an alternating grid at equal elapsed time as well as equal point count. Record positioning, dwell and failures. Keep the reference sealed until routes and predictions are saved.
4. Report per-specimen differences, misses, false alarms and uncertainty. Preserve negative results. A revised rule needs its own fresh evaluation.

[Blank pilot record](PILOT.md) and [trial log template](trial_log.csv) for the next study.
