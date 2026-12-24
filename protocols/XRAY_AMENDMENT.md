# Amendment to the X-ray protocol

Written 2026-12-22 16:13 EST, revised and locked 2026-12-22 16:20 EST. It changes [XRAY_TEST.md](XRAY_TEST.md), which stays as it was. Everything not named here is unchanged, including the question, the strategies, their settings, the mapper and the win rule.

**What was known when this was written.** One panel, TC-24-31-1, had been opened on 2026-12-21. For the other five, only the public text descriptions and file sizes had been read: impact energies of 24.1 to 29.5 J, and the scanner settings. No scan, photo, damage image or measurement from them had been opened. No scan strategy had been run on any of the six.

## What changes, and why

| Locked rule | Amended rule | Reason |
|---|---|---|
| Six test panels | Five: TC-24-31-2, TC-24-32-1, TC-24-32-2, TC-24-33-1, TC-24-33-2 | TC-24-31-1 has been opened. It is used for rehearsal only and is never scored |
| 2 mm cells, 32 mm windows | Still 16 x 16 cells. The cell is the largest of 2, 1.75, 1.5 and 1.25 mm whose window fits every panel's X-ray view, with 1 mm to spare, at the smallest scale below. All panels use the same cell | The opened panel's view is about 38 x 31 mm or less |
| Window corners on the cell grid | Any 0.25 mm offset | Few whole-cell positions fit in a small view |
| X-ray scale not mentioned | Six scales, see below | It is not documented in the files read so far |
| X-ray threshold chosen by looking at each panel | The three thresholds chosen on TC-24-31-1 from X-ray alone, multiplied by the ratio of carbon-to-air gray contrast. Nobody looks at a test panel first | Removes a judgment call |
| A panel is dropped if the X-ray misses the damage | A panel is dropped only if its files are missing or unreadable, or if fewer than 20 window positions hold 3 to 230 damaged cells at any scale | Same intent, now a number |

## The X-ray scale

On TC-24-31-1 the scale was fitted by matching the X-ray outline to the ultrasound outline. That is not independent, so the fit is not used here.

Each panel's scale now starts from its own X-ray: 24 carbon plies of nominally 0.1905 mm, divided by their height in slices. This assumes equal spacing between slices and between pixels. On TC-24-31-1 that estimate came out about 14% below the fitted scale, and the disagreement is unresolved. The test is therefore scored at 0.95, 1.00, 1.05, 1.10, 1.15 and 1.20 times the estimate.

The rule below is strict on purpose. On simulated panels with a known answer, edge search won on all five at the true scale and lost at a scale 9% too large. A wrong scale can therefore hide a real gain.

The project file of TC-24-31-1 may state the true scale. If a documented scale is found before any test panel is opened, this amendment is revised and dated again.

## Primary comparison

Edge search minus regular grid, IoU at 24 of 256 readings, panels weighted equally, as before. **The finding counts as confirmed only if all of this is true at every one of the six scales:**

1. the 95% bootstrap interval over panels is above zero
2. edge search wins on at least four of the five panels (the locked rule: all but one)

If any panel is dropped, the result is "not confirmed", whatever the scores. Holding at some scales but not all is "not confirmed". The exact one-sided sign-flip p-value is reported beside it. With five panels it cannot be below 0.031, and with one loss it cannot be below 0.062, so even a pass is modest evidence.

## Secondary, no pass or fail

As in the locked protocol, plus the travel-aware edge search from [TRAVEL_TEST.md](TRAVEL_TEST.md) at its locked penalty and budget, counted in cells.

## Alignment

For each panel, one of eight orientations is chosen by the best average overlap of the two complete damage maps across the six scales. The best shift is then found at each scale, with the X-ray view within 12 mm of the panel center. Overlap is counted inside the X-ray view only. Edge search and the grid are graded against the same map, so a poor alignment hurts both.

## Order of work

1. `inventory` lists file names, image sizes and scanner settings of all panels. It decodes no test image and shows no waveform.
2. `rehearse` reads TC-24-31-1 only. It must reproduce the damaged share found by hand, overlap the ultrasound by more than 0.8, and cover the fitted scale.
3. The program may be corrected during steps 1 and 2 only. Each version is logged in [fingerprints.txt](fingerprints.txt). It is final when `run` starts, and `run` refuses to start if the program differs from the rehearsed and locked version.
4. `run` reads and scores all five panels once. It shows no damage and no score until all are scored.
5. If `run` stops because it cannot read a file, only file-reading code may change. The change and the attempt are logged. The rules above may not change.

Results are reported whatever they show.
