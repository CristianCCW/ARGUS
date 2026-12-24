# X-ray reference protocol

Written 2026-12-21 21:17 EST, before any file from this dataset was downloaded or opened. Only the public description had been read.

**Question.** Does following the damage edge still beat a regular grid when X-ray CT, not another ultrasound scan, decides what is damaged?

**Data.** Ellison and Kim (2020), UC San Diego, doi.org/10.6075/J01C1V8V, CC BY 4.0. Six flat carbon-fiber panels (TC-24-31-1 to TC-24-33-2), each with pulse-echo ultrasound and X-ray CT after impact.

**Nothing is tuned here.** All six panels are test panels. Strategies, settings and the mapper are those chosen on three Cranfield coupons.

- ultrasound.py SHA-256 75e770ab83751227633521579e611c9334daa61f244dde795391c874ecd3bb33
- ussettings.json SHA-256 76080e16076eb569503e4c62666926de11611599e79b903a18bce84db3521116

**Reading.** Loss of back-wall echo relative to an undamaged area of the same panel, on 2 mm cells, computed as in the Cranfield study. Gate positions may be set from each panel's undamaged waveforms.

**Reference.** CT damage at any depth, projected onto the panel surface. Enclosed holes are filled and regions under 10 mm² removed. A cell is damaged when at least half of it is. The CT threshold is chosen by looking at CT slices alone, before the ultrasound is overlaid and before any strategy runs. A looser and a stricter threshold are saved at the same time and reported too.

**Alignment.** Panel edges, markers or documented positions if available. Otherwise a rigid shift, with rotation or mirroring in 90 degree steps, that best matches the two complete maps. The method used is reported. No strategy sees either complete map.

**Windows.** 40 random 16 x 16 cell windows per panel and cue condition, inside the area covered by both scans, with 3 to 230 damaged cells and random flips. Up to 40 clean windows per panel if the scans contain them. Cue conditions are simulated as before.

**Exclusions.** A panel is dropped only if its files are missing or unreadable, or the CT does not cover the damage. This is decided before any strategy runs, and named in the report.

**Primary comparison.** Edge search minus regular grid, IoU at 24 of 256 readings, panels weighted equally. The Cranfield finding counts as confirmed only if the 95% bootstrap interval over panels is above zero and edge search wins on at least five of six panels (all but one if a panel is excluded). Anything else is reported as not confirmed.

**Secondary.** Edge search against every other strategy, budgets of 12 and 48, share of windows where damage is found, false alarms on clean windows, the score of the complete ultrasound scan, and results under the looser and stricter CT thresholds.

**Photographs.** If surface photographs can be aligned, a real camera cue is a separate exploratory analysis. It cannot change the primary result.

Scored once. Results are reported whatever they show.
