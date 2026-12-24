# ARGUS · Adaptive inspection of aerospace composites

`Python 3.12`  `PyTorch`  `Offline browser demo`  [Checks](https://github.com/CristianCCW/ARGUS/actions/workflows/checks.yml) · [Reproduction guide](docs/REPRODUCE.md)

**Where is the hidden damage, and when is the answer wrong?**

A dropped tool can crack a composite aircraft skin inside and leave almost no mark. ARGUS tests ways to find that damage with few measurements, on public aerospace and factory data, and reports the tests that failed next to the ones that worked.

**[Download the interactive demo](ARGUS.html?raw=1)** · [54-second video](demo.mp4) · [Paper](manuscript.pdf) · [Full results](docs/RESULTS.md)

![A short sequence from the ARGUS walkthrough](figures/tour.gif)

### Try it in one minute

1. Save **ARGUS.html** using GitHub’s download button and open it locally in Chrome. It runs offline.
2. Drag the capsule from **Aircraft** to **Real scan**. The aircraft illustrates the inspection location. The scan comes from a measured coupon.
3. Compare the grid and edge search at 24 readings. On six coupons, edge search improved average map overlap from **0.587 to 0.689**. The probe also traveled **382 mm versus 128 mm**. Which would you choose if motion dominated inspection time?
4. Press **/** to explore saved answers. [See the trade-off calculation](docs/REVIEW.md).

### How the replay works

```mermaid
flowchart LR
  A[Calibrated ultrasound map] --> B[Reveal selected reading]
  B --> C[Update damage estimate]
  C --> D{24 readings?}
  D -->|No| E[Choose next location]
  E --> B
  D -->|Yes| F[Score overlap and travel]
  G[Reference mask] --> F
  F --> H[Saved results and offline demo]
```

The strategy sees only visited readings. The reference enters at scoring. The separate [CT study](protocols/XRAY_AMENDMENT.md) asks whether the advantage survives a different imaging method.

## What held up

| Finding | Result |
|---|---|
| **Follow the damage edge.** Six impacted carbon-fiber coupons, 24 of 256 readings | 0.689 map overlap against 0.587 for a regular grid |
| **It also won on another lab's glass-fiber panels.** Nine traced damage outlines, rules locked first, scored once. The probe readings were simulated | 0.792 against 0.752, ahead on 9 of 9 panels |
| **Read the whole dent, not only its depth.** 113 held-back coupons, familiar plate thickness | Error in hidden damage radius 1.51 mm against 2.18 mm |
| **Train on varied lighting.** Three training runs, on ten test parts used in earlier versions | 54.2% overlap in dim light against 39.5% |
| **A stronger network is about level with published work.** Official KolektorSDD2 split, three training runs. I had scored other models on these test images before | 95.3% image average precision against 95.4% |

## What is unsettled

| Finding | Result |
|---|---|
| **Edge search on a stiffened panel** | First test +0.030, too uncertain to count. After I fixed the echo reading it was +0.099, but those sites had been scored before |
| **The surface network on 2,443 weld X-rays** | It passed its preset target with an AUC of 0.824. Plain image contrast then scored 0.925, so the network adds nothing here |

## What did not hold up

| Finding | Result |
|---|---|
| **Edge search moves the probe more** | 382 mm against 128 mm for a grid with 24 readings. It only pays off when each reading is slow |
| **Edge search that counts its own travel missed its target.** Same budget of travel and reading time as a 24-point grid, rule locked first, coupons used before | +0.044 map overlap, but only four of six coupons. The rule needed five |
| **A camera cue did not help the probe.** ARGUS Trust was my planned main strategy | 0.007 behind edge search, which ignores the camera |
| **Dent shape at a new plate thickness** | 2.54 mm error against 2.26 mm for depth alone |
| **The surface model on a new product.** Blind test, 1,004 images | Overlap fell from 58.3% to 1.1% |

Overlap is intersection over union (IoU). Intervals, all strategies and every limit are in [docs/RESULTS.md](docs/RESULTS.md).

## Why you can check these numbers

- **Rules first.** The question, data and scoring rule of each main test were written before it was scored. They are in [protocols/](protocols), with fingerprints of the frozen programs.
- **Scored once.** The scoring programs refuse to run again while their result file exists.
- **Tested.** `pytest` recomputes a sample of the results and the whole glass-fiber test, checks that no strategy uses a cell it has not visited, and compares the browser with Python over 5,120,000 pixels per model.

```
python -m pip install -r requirements.txt -r requirements-dev.txt
pytest
```

## Limits

ARGUS has never inspected an aircraft and must not be used for maintenance decisions. The camera cue in the coupon study and all probe readings in the glass-fiber study are simulated. The coupon study replays an already calibrated scan, so it shows where a probe would go and not how it would behave. Six coupons and nine panels are small samples. Edge search is a known method, applied here and not invented here. On the stiffened panel each reading was scaled with data from the complete scan. [What a skeptical reviewer would ask](docs/RESULTS.md#what-a-skeptical-reviewer-would-ask) has the numbers. The aircraft, its ribs and its plies are drawings.

One comparison is still open: judging the scan strategies by X-ray CT. The [rules](protocols/XRAY_AMENDMENT.md) are locked, and only archive metadata has been inspected for the five test panels. [Preflight stopped before scoring](protocols/XRAY_REHEARSAL.md#why-the-five-panel-run-is-on-hold) because scan timing could not be verified. The project uses public data only.

## Find your way around

[Interview practice and contribution checklist](docs/INTERVIEW.md)

| Folder | Contents |
|---|---|
| [src/](src) | Experiments, training, and the app, paper and video builders |
| [tests/](tests) | The checks above |
| [protocols/](protocols) | Rules written before each test, and the locked originals |
| [results/](results), [data/](data), [models/](models) | Saved scores, derived maps and measurements, the U-Net |
| [app/](app) | Source of the browser app |
| [docs/](docs) | [Results](docs/RESULTS.md), [how to reproduce them](docs/REPRODUCE.md), [data sources and licenses](docs/DATA.md), [travel and time](docs/REVIEW.md), [weld X-rays](docs/RADIOGRAPH.md), [plan for a lab study](docs/FIELD_GUIDE.md), [first simulator](docs/SIMULATOR.md) |

The app and paper include KolektorSDD material under CC BY-NC-SA 4.0. See [docs/DATA.md](docs/DATA.md) before sharing copies.
