# Travel-aware scan protocol

Written 2026-12-22 15:43 EST, before this method was run on any test coupon.

**This is not a blind test.** The six test coupons have been scored several times with other methods. I already knew that edge search beats the grid there at equal readings, and that it moves the probe about three times as far. What is new is the method and the cost rule. Both were fixed on the three development coupons.

**Question.** Does following the damage edge still beat a regular grid when probe travel counts, not only the number of readings?

**Cost.** Readings x R + distance moved, in mm. R is how far the probe could have moved in the time one reading takes. Distance is straight-line travel between 2 mm cells inside one 32 mm window. The first reading is free to reach. Acceleration, coupling and computing time are ignored.

**Method.** The published edge search, minus a penalty for each cell of travel to the next point. All its other settings are unchanged. With a penalty of zero it takes exactly the published path. It stops when the next reading would exceed the budget.

**Grid.** Any regular grid from 2 x 2 to 16 x 16 points with up to 96 readings, walked back and forth along its shorter route. The best grid that fits the budget was chosen on the development coupons, just as the penalty was. The grid therefore gets the same tuning.

**Map and echo.** Both sides use the published mapper. Echo gates come from the healthy strip alone, so no strategy benefits from the complete scan.

**Data.** Cranfield WP2, six test coupons, 40 windows for each of three cue conditions, seed 23. Edge search does not use the cue. Clean windows are left out, because map overlap is undefined there. Coupons are weighted equally.

**Primary comparison.** R = 10 mm, with the budget of the published 24-point grid (368 mm). Travel-aware edge search minus the chosen grid, in map overlap (IoU). It holds only if all three are true:

1. the 95% bootstrap interval over coupons is above zero
2. edge search wins on at least five of six coupons
3. the exact one-sided sign-flip p-value is below 0.05

Anything else is reported as not holding.

**Secondary, no pass or fail.** R of 2, 5, 20 and 50 mm; the budget of the 48-point grid; the published edge search stopped at the same budget; 40 other random draws of the windows.

**Known limits.** This replays finished maps. No probe was moved. It applies to probes that stop for each reading. A probe that records while moving gets the readings along its path for free, and there a plain raster scan is the sensible choice.

Scored once. Results are reported whatever they show.
