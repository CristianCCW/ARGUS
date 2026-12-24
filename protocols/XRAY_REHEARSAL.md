# Rehearsal of the blind X-ray test

Written 2026-12-23, after `inventory` and `rehearse` ran on TC-24-31-1, the one panel opened earlier. **No test panel has been downloaded or opened, and no scan strategy has been run on any of the six.** The [locked rules](XRAY_AMENDMENT.md) and the locked program are unchanged. This is a check of the file reading, not a result.

## It passed on the first run

| Check fixed in the locked program | Outcome |
|---|---|
| The scale fitted by hand (0.01625 mm) is inside the six tested scales | Yes, 0.0130 to 0.0164 mm |
| The damaged share of the X-ray view is within 0.05 of the hand analysis | Yes, both 0.485 |
| X-ray and ultrasound outlines overlap by more than 0.8 at some scale | Yes, up to 0.906 |
| A 16 x 16 window fits | Yes, with 1.25 mm cells |
| The undamaged frame is quiet in the ultrasound | Yes, 99% of it loses less than 0.24 |

The program also picked the orientation that the hand analysis had found from fiber directions, a turn of 270 degrees and a mirror. Its X-ray outline matches the one made by hand with 0.995 IoU. Before this it had only run on simulated files. The numbers are in [results/xray_rehearsal.json](../results/xray_rehearsal.json).

## What to worry about

- **The orientation was a close call.** Averaged over the six scales, the right orientation overlaps by 0.781 and the runner-up by 0.772. At the two smallest scales a wrong orientation scores higher. A test panel could therefore be aligned wrongly. Edge search and the grid are graded on the same map, so a mistake makes both look worse and can hide a real gain.
- **The scale is at the edge of the range.** The overlap still rises at the largest scale, 1.20 times the ply estimate. The rule needs a win at all six scales, including those that look too small here. A real gain may well end as "not confirmed".
- **The files do not state the X-ray scale.** The image tags hold a default of 120 pixels per inch.
- **Size.** The five test panels are about 50 GB, and one X-ray archive alone is 26.7 GB. It may need more memory than a small laptop has.

These points were found on the rehearsal panel only. They are written down before the test so that they cannot become excuses after it.
