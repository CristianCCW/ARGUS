# Glass-fibre panel protocol

Written 2026-12-23, before any image, outline, metrics table, plot or video of this dataset was opened. The lock time is in [fingerprints.txt](fingerprints.txt).

**Question.** Edge search beat the regular grid on six carbon-fibre coupons. With the same frozen settings, does it still win on damage from another laboratory, another material and a much harder impact?

**Data.** Castro, Amaral and Castro, CC BY 4.0, doi.org/10.5281/zenodo.24338325. Glass-fibre panels of nine laminate designs, hit by a 5 mm steel ball at about 480 m/s. The authors traced the outline of the visible damage by hand on one panel per design. Those nine outlines are the truth here and are used as published.

**The readings are simulated.** Nobody published ultrasound of this damage, so this test cannot show how a probe behaves on glass fibre. It tests one thing: where the search sends the probe when the damage has a real, unfamiliar shape. Each simulated reading is a real echo reading drawn at random from the three carbon development coupons, taken from a cell in the same position relative to its damage (six kinds: healthy, healthy beside damage, under half damaged, over half damaged, fully damaged at the rim, fully damaged inside). Neighbouring errors are drawn independently, which real scans may not obey.

**Panels.** 16 x 16 cells of 6.25 mm, which covers the 100 mm test window of the rig. The cell size comes from the rig, not from the size of the damage. Settings are in cells and stay as they were. The window is placed 40 times per panel at a random position inside the 140 mm specimen, with random quarter turns and flips. A cell is damaged when at least half of it lies inside the outline. A placement needs at least 3 damaged cells.

**Strategies.** Grid, Boundary (edge search), Coverage and Bayesian, from `results/ussettings.json`, with the shared mapper. Camera-led methods are left out because there is no matching surface cue. Nothing is tuned.

**Main result.** Overlap (IoU) with the traced outline at 24 of 256 readings, averaged over the 40 placements of each panel, edge search minus grid. The nine panels count equally. The interval is a 95% bootstrap over the nine panels.

**Confirmed only if** all nine panels are usable, the whole interval is above zero, and edge search wins on at least 8 of the 9 panels. Anything else is reported as not confirmed.

**Also reported, with no claim attached.** 12 and 48 readings, probe travel, the two other strategies, perfect readings (the damaged share of each cell), and a harder case where one reading in ten is replaced by a random value.

**What was known before the lock.**
- The dataset's description, its README files and its file names. They give total crack areas for four designs, added up through the thickness: BI6 3,694 mm², BI10 5,352 mm², BI14 5,588 mm², BI18 6,904 mm². These are not the outlines' areas.
- The source code of the authors' `damage_area.py`, without its results. It compares BI6 with the other BI designs and counts panels whose damage reaches the edge of the 100 mm window.
- The scoring program had been run on invented shapes only: wavy ellipses 25 to 90 mm long. Edge search won there by 0.07 to 0.10, so a win on compact real shapes would be no surprise. Long, thin, star-shaped or very large damage is where it could fail.

**Limits.** One traced panel per design, so nine panels in total. Outlines were drawn by eye on photographs and show the damage visible from outside, not each hidden layer. All nine shots went through the panel, which is far more severe than a tool drop.

**Run once.** `python src/glass.py run delamination_traces.json` refuses to run a second time.
