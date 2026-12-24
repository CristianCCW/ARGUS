# Real ultrasound protocol

Written 2026-12-21 20:39 EST. The damage maps of all coupons had been viewed. No scan strategy had been run on any of them.

**Question.** With 24 probe positions out of 256, which strategy maps real impact damage best, and what happens when the surface cue is wrong?

**Data.** Cranfield University, CompInnova project, CC BY 4.0, doi.org/10.5281/zenodo.4405277. Nine impacted carbon-fibre coupons were scanned in 2018 with a 5 MHz wheel probe and again in 2020 with a 10 MHz phased array.

**Two scans, two jobs.** A strategy only receives readings from the 2020 scan. It is graded against the 2018 scan. The reading is the loss of back-wall echo relative to a 15 mm strip at one end of the coupon. Reference damage is a back-wall loss above 0.5 (6 dB), with enclosed holes filled and regions under 10 mm² removed. The scans are aligned by translation using both complete maps, which no strategy sees.

**Panels.** 16 x 16 cells of 2 mm, taken from random positions along each coupon with random flips and a random wrap across the width, so that always probing the middle cannot win. 40 panels per coupon per cue condition, each containing at least 3 damaged cells, plus 40 clean panels.

**Surface cue is simulated.** The dataset has no photographs. Aligned, Hidden and Misleading cues follow the same formula as the ARGUS simulator.

**Coupons.** Development: 1.6 mm 4 J, 1.6 mm 8 J (A), 3.2 mm 8 J (A). Test: 1.6 mm 2.5 J, 8 J (B) and 12 J, 3.2 mm 8 J (B), 12 J and 20 J. Settings are chosen on development coupons only. Test coupons are run once.

**Strategies.** Regular 4 x 6 grid, maximum coverage, camera-led, the original ARGUS rule, Gaussian-process Bayesian optimization (upper confidence bound), Gaussian-process boundary search, and ARGUS Trust. Trust keeps two explanations, one where the cue predicts damage and one where it does not, and reweights them by how well each predicted the readings so far.

**One mapper.** Every strategy is graded with the same Gaussian-process map, which uses ultrasound readings only. The camera can suggest where to look but never counts as evidence of damage.

**Results.** Overlap (IoU) with the 2018 reference and the share of damaged panels where at least one probe lands on damage. Means give each coupon equal weight. The complete 2020 scan is graded the same way to show the best score any strategy could expect. Primary comparison: Trust against Bayesian optimization and against camera-led scanning, averaged over the three cue conditions.
