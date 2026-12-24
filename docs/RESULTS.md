# Full results

Every table behind the [README](../README.md), with its limits. The numbers come from [results/](../results), and `pytest` recomputes a sample of them.

## Real ultrasound: where should the probe go next?

[Cranfield University](https://doi.org/10.5281/zenodo.4405277) scanned the same nine coupons in 2018 and 2020 after impacts of 2.5 to 20 J. Strategies read the 2020 scan and are graded against the 2018 scan. Three coupons set the parameters and six were scored once. Values are mask overlap (IoU) with 24 of 256 readings.

| Strategy | Aligned cue | Hidden cue | Misleading cue | Average | Damage found |
|---|---:|---:|---:|---:|---:|
| Edge search | 0.692 | 0.674 | 0.700 | **0.689** | 99.6% |
| ARGUS Trust | 0.686 | 0.670 | 0.691 | 0.682 | 99.0% |
| Bayesian optimization | 0.656 | 0.647 | 0.679 | 0.661 | 98.6% |
| Maximum spacing | 0.617 | 0.580 | 0.619 | 0.605 | 96.1% |
| Original ARGUS rule | 0.587 | 0.564 | 0.615 | 0.589 | 97.5% |
| Regular grid | 0.607 | 0.557 | 0.596 | 0.587 | 93.1% |
| Camera-led | 0.616 | 0.570 | 0.459 | 0.548 | 92.2% |

- Edge search minus regular grid: +0.102 (95% interval +0.064 to +0.146). This was a secondary comparison. Intervals resample six coupons, so they are rough.
- The complete 2020 scan scores 0.735 against the 2018 reference. That is a rough practical ceiling.
- **The surface cue is simulated.** The dataset has no photographs. Both scans are ultrasonic, so this is not an independent check like X-ray CT.
- Settings were searched twice on the development coupons, because the first search ended at the edge of its ranges. The test coupons were scored after that. Probe spacings (0.6 and 0.8 mm) were inferred from the data.
- Edge search is a known method (Bryan et al., 2005). Bayesian optimization for ultrasonic inspection was studied by [Fuentes et al. (2020)](https://doi.org/10.1016/j.ymssp.2020.106897). The rival here is a basic version, not their full system.

The rules were written first, in [ULTRASOUND_TEST.md](../protocols/ULTRASOUND_TEST.md).

### Another lab, another material: nine glass-fiber panels

[Castro, Amaral and Castro](https://doi.org/10.5281/zenodo.24338325) fired a 5 mm steel ball through glass-fiber panels at about 480 m/s and traced the visible damage by hand on one panel of each of nine laminate designs. The settings are the frozen ones from the carbon coupons. The [rules](../protocols/GLASS_TEST.md) and the program were fingerprinted before any image or outline was opened, and the test was scored once.

**The outlines are real and the probe readings are simulated.** Nobody published ultrasound of this damage. Each reading is a real echo value drawn from the carbon development coupons, from a cell in the same position relative to its damage. The test shows where the search sends the probe on unfamiliar shapes, not how a probe behaves on glass fiber.

| Strategy, simulated readings | 12 readings | 24 readings | 48 readings |
|---|---:|---:|---:|
| Edge search | 0.681 | **0.792** | 0.853 |
| Bayesian optimization | 0.624 | 0.767 | 0.811 |
| Regular grid | 0.682 | 0.752 | 0.807 |
| Maximum spacing | 0.633 | 0.751 | 0.811 |

| Panel | CP | PB2 | PB3 | PB4 | PB6 | BI6 | BI10 | BI14 | BI18 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Edge search, 24 readings | 0.730 | 0.770 | 0.758 | 0.768 | 0.758 | 0.803 | 0.832 | 0.849 | 0.860 |
| Regular grid, 24 readings | 0.697 | 0.731 | 0.710 | 0.704 | 0.712 | 0.751 | 0.818 | 0.810 | 0.837 |

- **Confirmed by the locked rule.** Edge search minus grid is +0.040 (95% interval +0.031 to +0.049), ahead on 9 of 9 panels. The rule asked for an interval above zero and at least 8 wins.
- **No gain at 12 readings** (-0.001, ahead on 4 of 9). At 48 readings the gain is +0.046.
- With perfect readings the gain is +0.051. With one reading in ten replaced by a random value it is +0.038, on 8 of 9 panels.
- **The probe travels further.** Edge search moves 1,039 mm on average. The same 24 grid points walked back and forth take 400 mm. A 48-point grid takes 606 mm and scores 0.807, better than edge search with 24. Edge search pays off when readings are slow, not when moving is.
- The gain is less than half of the one on the carbon coupons, and rehearsals on invented shapes had shown 0.07 to 0.10.
- One traced panel per design, drawn by eye on photographs. All shots went through the panel, which is far more severe than a tool drop.
- Before the lock I had read the dataset's description, READMEs and file names. They give total crack areas for four of the nine designs.

### A harder structure: the stiffened panel

Cranfield also scanned a curved, stiffened [demonstrator panel](https://doi.org/10.5281/zenodo.4405106) with barely visible impact damage. The strategies were unchanged. The rules in [PANEL_TEST.md](../protocols/PANEL_TEST.md) were written after viewing three development sites and before any strategy ran.

| Eight test sites, 24 of 256 readings | Average IoU |
|---|---:|
| ARGUS Trust | 0.290 |
| Edge search | 0.276 |
| Original ARGUS rule | 0.266 |
| Bayesian optimization | 0.248 |
| Regular grid | 0.245 |
| Camera-led | 0.232 |
| Maximum spacing | 0.226 |

- **The result did not hold up.** Edge search minus grid was +0.030 (95% interval -0.024 to +0.084), with wins on 6 of 8 sites.
- Seven sites are graded against their own complete scan, which is not an independent check. D4 is graded against three later scans. Site D1 could not be mapped.

### Fixing the stiffener edges

![Damage maps before and after the fix](../figures/structure_fix.png)

**The cause.** Beside a stiffener flange no wall echo comes back. The first reading then locked onto ringing from the front surface and compared noise with noise. The new reading ([src/structure.py](../src/structure.py)) looks for a wall only where one can be, follows slanted edges, and marks the rest **unreadable** (blue).

To compare them fairly I added damage of known shape to the real scans of the eight sites, under rules locked first in [STRUCTURE_TEST.md](../protocols/STRUCTURE_TEST.md).

| Seeded damage, average IoU | First reading | New reading |
|---|---:|---:|
| Within 4 mm of a stiffener edge | 0.550 | **0.617** |
| Flange peeling off the skin | 0.927 | **0.949** |
| Open skin or flange | 0.945 | 0.945 |

- **The fix works by the locked rule.** The gain at edges is +0.067 (95% interval +0.049 to +0.087), on all eight sites. It is a modest gain.
- **Repeat scans agree better.** Four separate scans of site D4 overlap by 0.70 on average, up from 0.49.
- **Scan strategies, second look.** Edge search minus grid is +0.099 (+0.032 to +0.169), winning at 6 of 7 sites. These sites had been scored before, so this is not a blind confirmation. The new reading also changes the reference map.
- Site D3 dropped out because its only mapped region lies in an unreadable strip. It had counted against edge search. Keeping it at its old score gives +0.078 (+0.005 to +0.150).
- **What is still missing.** Between 14% and 24% of each test scan is unreadable. Damage there stays hidden and would need an angled probe or a different method.
- An earlier version of this project guessed that many mapped regions were stiffener edges. That was mostly wrong: they remain after the fix.

### What a skeptical reviewer would ask

These checks were added after ARGUS 9, on specimens that had already been scored. They are exploratory, one fixed variant each, and no setting changed. `python src/review.py` recomputes them.

**Is edge search faster?** Not shown. It needs fewer readings, but it moves the probe much farther. Travel is straight-line distance inside one 32 mm window, with the grid visited row by row.

| Readings | Edge search, IoU | Edge search, travel | Grid, IoU | Grid, travel |
|---:|---:|---:|---:|---:|
| 12 | 0.577 | 172 mm | 0.519 | 94 mm |
| 24 | 0.689 | 382 mm | 0.587 | 128 mm |
| 48 | 0.707 | 747 mm | 0.646 | 194 mm |

Edge search with 24 readings scores above a grid with 48. It is also quicker only if one reading takes longer than moving the probe about 8 mm. These scans came from arrays that read 57 beams at once, so on that equipment a full scan is the sensible choice. The result matters for single-point probes with slow readings.

**What if the search counts its own travel?** It did not pass. I added a travel penalty to edge search, tuned it on the three development coupons, and locked a pass rule in [TRAVEL_TEST.md](../protocols/TRAVEL_TEST.md) before scoring. The six test coupons had been used before, so this was never a blind test. Both sides get the same budget, counted as readings x R plus distance moved. R is how far the probe could move in the time one reading takes.

| R | Budget | Travel-aware edge search, IoU | Published edge search, IoU | Best grid, IoU | Travel-aware minus grid (95% interval) | Coupons won |
|---:|---:|---:|---:|---:|---:|---:|
| 2 mm | 176 mm | 0.599 | 0.521 | 0.589 | +0.010 (-0.021 to +0.054) | 3 of 6 |
| 2 mm | 290 mm | 0.682 | 0.631 | 0.640 | +0.041 (+0.012 to +0.083) | 6 of 6 |
| 5 mm | 248 mm | 0.625 | 0.565 | 0.589 | +0.036 (+0.001 to +0.081) | 4 of 6 |
| 5 mm | 434 mm | 0.695 | 0.659 | 0.640 | +0.054 (+0.026 to +0.097) | 6 of 6 |
| **10 mm** | 368 mm | 0.632 | 0.610 | 0.589 | +0.044 (-0.001 to +0.102) | 4 of 6 |
| 10 mm | 674 mm | 0.697 | 0.685 | 0.640 | +0.057 (+0.028 to +0.101) | 6 of 6 |
| 20 mm | 608 mm | 0.649 | 0.638 | 0.589 | +0.061 (+0.028 to +0.096) | 6 of 6 |
| 20 mm | 1154 mm | 0.699 | 0.697 | 0.640 | +0.058 (+0.032 to +0.099) | 6 of 6 |
| 50 mm | 1328 mm | 0.669 | 0.662 | 0.589 | +0.080 (+0.036 to +0.136) | 6 of 6 |
| 50 mm | 2594 mm | 0.698 | 0.700 | 0.640 | +0.058 (+0.035 to +0.093) | 6 of 6 |

- **The locked comparison, in bold, failed.** The rule needed an interval above zero, five of six coupons and p below 0.05. It got +0.044, an interval that touches zero, four of six coupons and p = 0.09.
- The average gain is positive in every row. In seven of the nine other rows edge search won on all six coupons. Those rows were declared as secondary, they share the same six coupons, and they cannot replace the failed one.
- Over 40 other random draws of the windows the locked gain stayed between +0.044 and +0.072, with at least four of six coupons won. The locked draw came out slightly below all of them, and its result stands. With only six coupons, one or two specimens decide the outcome.
- The advantage shrinks as readings get cheaper. At R = 2 mm with the small budget there is no clear gain. A probe that records while it moves gets readings along its path for free, and there a plain raster scan is the sensible choice.

**Do the strategies see data they did not pay for?** Partly. No strategy uses the value of a cell before visiting it, and a test proves that. The scaling of each value is another matter.

- *Coupons.* The echo gate was placed using the complete 2020 scan. With the gate set from the healthy 15 mm strip alone, the gain is +0.098 instead of +0.102, still on six of six coupons. An earlier version of this page said +0.091. That run had also drawn different windows for three coupons, so it mixed two changes. The strip itself is not counted in the 24 readings.
- *Stiffened panel.* Each reading is scaled by the median beam of its scan line, and the new reading also uses the complete scan. Those panel results replay finished maps. They do not show that a live scan could do the same.

**Was the draw of test windows lucky?** No. Over 40 new random draws from the same six coupons the gain stayed between +0.091 and +0.110, on all six coupons every time. This covers the choice of windows, not new coupons.

**How strong is the evidence?** An exact one-sided sign-flip test gives p = 0.016 on six coupons, the smallest value six coupons can give. The first panel test gives p = 0.17. The second look gives p = 0.031, but its sites had been scored before, so that number is not a confirmation.

**Can it be confirmed blind on public data?** Not with the two Cranfield sets. All nine coupons and all eleven scanned panel sites have been used. The [glass-fiber test](#another-lab-another-material-nine-glass-fiber-panels) was fresh and locked first, but its probe readings are simulated. Five unused UC San Diego panels have both ultrasound and X-ray CT. The rules for them are locked in [XRAY_AMENDMENT.md](../protocols/XRAY_AMENDMENT.md). The program passed its [rehearsal](../protocols/XRAY_REHEARSAL.md) on the panel that was already open, and the test has not been run.

### Does X-ray agree with the ultrasound?

![Ultrasound damage with the X-ray outline, X-ray cracks, and ultrasound echo depth](../figures/xray_match.png)

On one impacted panel from UC San Diego, the X-ray and ultrasound damage outlines overlap by 0.90 IoU. The X-ray scale had to be fitted, so the matching size is partly by construction. The matching shape is not. No scan strategy was run on this panel. Details are in [XRAY_NOTES.md](../protocols/XRAY_NOTES.md).

## Dent check: how far does the damage go?

Hasebe et al. struck T800S/3900-2B carbon-fiber coupons, measured each dent and found the internal damage area by ultrasound. The models see the dent map and plate thickness, never the impact energy. They were developed on 168 coupons with 8 and 16 plies. The 113 coupons with 24 plies were scored once, under rules written first in [DENT_TEST.md](../protocols/DENT_TEST.md). Values are the mean error in hidden damage radius. The true average is 9.6 mm.

| Situation | No dent data | Dent depth | Full dent shape | Shape minus depth (95% interval) |
|---|---:|---:|---:|---:|
| Familiar thickness, new layup | 2.84 mm | 2.18 mm | **1.51 mm** | -0.67 (-0.97 to -0.37) |
| New thickness | 2.82 mm | 2.26 mm | 2.54 mm | +0.27 (-0.03 to +0.59) |

- In the familiar case, a suggested scan radius built to cover 90% of coupons covered 97.3%. It is cautious.
- The data gives one damage area per coupon, not an outline. Radius means a circle of equal area, and real damage can be irregular or off-center. This result cannot be fed into the scan-path test above.
- One material and one laboratory. Intervals leave out variation between layups.

## Blind test: a product the models never saw

[KolektorSDD2](https://www.vicos.si/resources/kolektorsdd2/) has 1,004 test images, 110 of them defective. The [protocol](../protocols/BLIND_TEST.md), model file and cutoffs were fixed before any image was opened.

| Model | Original product, IoU | New product, IoU |
|---|---:|---:|
| Extra Trees, frozen | 39.3% | 3.9% |
| U-Net in the app, frozen | 58.3% | 1.1% |
| U-Net trained on both products, 3-seed mean | 45.0% | 26.1% |

The new photographs are much darker and show a different material. Training on both products recovered part of the gap and cost 12 points on the original product. The app keeps the frozen single-product model.

## Published benchmark: how close is ARGUS to other work?

The studies above use custom splits, so they cannot be compared with papers. This one uses the official KolektorSDD2 training and test splits. The [protocol](../protocols/BENCHMARK_TEST.md) was locked before training. The network is a ResNet-18 encoder with a small decoder.

| Network | Image AP (95% interval) | Pixel IoU | Missed, of 110 | False alarms, of 894 |
|---|---:|---:|---:|---:|
| Pretrained, seed 38 | 96.5% (94.0% to 98.5%) | 61.9% | 16 | 5 |
| Pretrained, seed 1 | 95.3% (92.4% to 97.8%) | 60.9% | 12 | 19 |
| Pretrained, seed 2 | 94.1% (90.6% to 97.0%) | 61.8% | 10 | 20 |
| **Pretrained, mean** | **95.3%** | **61.5%** | 13 | 15 |
| Random start, seed 38 | 91.9% (87.7% to 95.4%) | 46.0% | 16 | 12 |
| Published, fully supervised ([Božič et al. 2021](https://doi.org/10.1016/j.compind.2021.103459)) | 95.4% | | | |

![Five defective test images with the annotation in pink and the network in green](../figures/benchmark.png)

- **About level with the published result.** The three runs range from 94.1% to 96.5%, so a gap of 0.1 points means nothing.
- **This test split was not fresh.** I had scored it twice before with other models, and those results led to this study. No test image or score was used to choose anything here.
- **Not a controlled comparison.** The published network has a different design and trained on the full training split. Mine held out every fifth image to choose cutoffs.
- **Pretrained weights helped here,** most clearly on the outlines. There is only one random-start run, so the size of the gain is uncertain.
- It still misses about one defective image in nine at the chosen cutoff.
- **Most misses are small defects.** In the smallest quarter of defective images (up to 560 of 64,000 pixels) the three networks found 21, 19 and 18 of 28. In the largest quarter they found all 27. This is not a probability-of-detection study: sizes are in pixels, the parts are factory parts, and there are too few small defects to state a reliably detected size.
- These networks are not in the app, which keeps the small one that runs in a browser.

## Weld X-rays: does the surface network transfer?

The frozen U-Net scored 2,443 weld X-rays from RIAWELC before their labels were joined, under [rules written first](../protocols/RADIOGRAPH.md). Higher scores should mean defective.

| Score per image | Area under the ROC curve (95% interval) |
|---|---:|
| U-Net, brightest 1% of its map, set before scoring (target 0.70) | 0.824 (0.754 to 0.893) |
| U-Net, highest pixel | 0.848 (0.785 to 0.910) |
| **Contrast of the image, no AI** | **0.925** (0.889 to 0.953) |
| Fine detail, no AI | 0.861 |
| Brightness, no AI | 0.548 |

- **The network adds nothing here.** It passed its target, but the spread of gray values in the image ranks the welds better. Its lead over the network has a 95% interval of +0.043 to +0.154. The three simple measures were tried after the labels were known, so they are a reality check and not a test, and the exact value of the best one is a little flattering.
- At the saved cutoff the network flags 495 of 1,843 defective images and none of the 600 clean ones.
- The images are crops from only 28 films, so they are not independent. The intervals resample films. Every official test image also has a copy in that dataset's training split, which does not matter here because ARGUS trained on none of it. Details are in [RADIOGRAPH.md](RADIOGRAPH.md).

## Surface model: results when the image changes

Mask overlap (IoU) on 80 photographs of ten parts the models never trained on. Higher is better.

| Test condition | Extra Trees | Plain U-Net, 3 seeds | Lighting U-Net, 3 seeds | Change in points (95% interval) | U-Net in the app |
|---|---:|---:|---:|---:|---:|
| Original | 39.3% | 60.0% | 57.2% | -2.7 (-5.5 to +0.1) | 58.3% |
| Dim | 13.9% | 39.5% | 54.2% | +14.7 (+10.4 to +17.4) | 54.8% |
| Bright | 40.8% | 53.3% | 55.6% | +2.2 (-2.6 to +6.5) | 56.4% |
| Blur | 12.5% | 49.5% | 45.5% | -4.0 (-9.2 to +1.1) | 51.9% |
| Noise | 37.3% | 49.3% | 56.2% | +6.8 (+4.2 to +9.8) | 58.1% |
| Tilt | 34.7% | 54.9% | 52.4% | -2.5 (-6.9 to +2.7) | 52.8% |
| CrackForest | 0.2% | 2.9% | 0.9% | -2.0 | 1.3% |

- Training on varied lighting raised dim-light overlap by 14.7 points. Only the dim and noise intervals exclude zero.
- It did not help everywhere. Overlap on the original photographs and blurred photographs was slightly lower, within the uncertainty of ten test parts.
- On original photographs the U-Net in the app marks at least one false pixel on 22 of 70 clean views, against 36 for Extra Trees. Used as an alarm, it would need a minimum-area rule and a fresh test.
- Neither recipe transfers to road cracks (CrackForest, 118 photographs). This is not a general crack detector.
- The app runs lighting seed 2. That choice used validation parts only, under a rule fixed before the new networks were scored on test images. An earlier single plain run scored 61.7% on original photographs and 26.8% in dim light.

The test parts were already familiar from earlier versions, and the dim-light failure on them motivated this study. Treat the improvement as a targeted follow-up that needs confirmation on new specimens.

## How the surface models were trained and scored

[ViCoS KolektorSDD](https://www2.vicos.si/resources/kolektorsdd/) contains industrial surface views of 50 defective components. Clean views can be other sides of defective items. No claim about screening entirely defect-free components follows. The custom split uses numeric component ID modulo five (0 test, 1 validation, others training). All views of a part stay together. There are 240 training, 79 validation and 80 test images. The official evaluation protocol differs. Do not compare these numbers directly to published results.

**U-Net.** Two levels, 8, 16 and 32 channels, trained on CPU for 16 epochs. The plain recipe uses flips and brightness offsets. The lighting recipe adds random exposure, noise and blur, and picks its epoch and cutoff on validation views at three exposures. The stress tests resemble that augmentation, apart from tilt and the road images. Intervals resample the ten test parts 5,000 times and average the three seeds in each draw.

### Classical models

The input is 160 × 400 grayscale. Original annotations are averaged into the smaller grid and thresholded at 64/255. This changes thin boundaries. Training takes all labeled defect pixels plus up to 520 uniformly drawn pixels per image, deduplicated. Scores are not calibrated probabilities. Features include intensity, directional contrast, local standard deviation and dark-line responses at several scales. Three supervised classifiers share features and data. Thresholds maximize pooled validation intersection over union on integer scores 0–255. Model selection also uses validation IoU.

| Model | Cutoff | Validation IoU | Test IoU | Pixel precision | Pixel recall | Dice |
|---|---:|---:|---:|---:|---:|---:|
| Logistic regression |247|26.3%|36.0%|66.8%|43.8%|52.9%|
| Extra Trees |223|28.9%|39.3%|69.2%|47.6%|56.4%|
| Histogram gradient boosting |246|28.1%|38.2%|66.6%|47.2%|55.3%|

IoU pools TP / (TP + FP + FN) across all views, including false positives in clean images. Extra Trees gained 3.36 percentage points over logistic regression. Its 95% percentile bootstrap interval was 25.1–52.4%, resampling ten test parts with replacement 2,000 times. The interval excludes retraining uncertainty. No claim of statistically reliable superiority. Per-image counts are in results/per_image.csv.

**Separate exploratory review rule.** An any-pixel alert flagged 36/70 clean views. After seeing this issue, we added a minimum connected area rule. Validation balanced accuracy selected 21 pixels among cutoffs 1–100, using eight neighbors. The rule flagged 9/10 positive and 2/70 negative test views. The rule does not change segmentation scores. Since its design followed test inspection, confirm on fresh specimens before treating these rates as independent evidence. A positive view can be flagged for the wrong location.
