# Plan for a lab study

This plan has not been carried out. I have no lab access now, so everything in ARGUS uses public data. It is kept here because it shows what a real experiment would need.

## Start with a question for a lab

“Could I use an approved teaching coupon with a known internal feature, a clean comparison coupon and an existing full ultrasonic grid for a student experiment? I want to see whether a misleading surface mark wastes a limited scan budget. Can we agree on which measurements, images and results may leave the lab?”

Ask first for archived, nonrestricted teaching data. Keep sponsored files and identifiers on approved systems. Obtain separate permission for public release. No need to buy an ultrasound instrument or access an aircraft.

## What the archived data suggests

- **Scan path.** On public scans of impacted carbon-fiber coupons, following the damage edge beat a regular grid at 24 readings. A simulated camera cue added nothing. On a stiffened panel the gain was not confirmed.
- **Dents.** The full shape of a dent predicted hidden damage size better than its depth, but only at a plate thickness the model had seen. Record the dent map as well as its depth, and include more than one coupon of each thickness.
- **Stiffeners.** Beside a flange, a straight-down probe gets no wall echo, and 14% to 24% of each public panel scan was unreadable. Ask whether an angled probe is available, and mark unreadable cells instead of filling them.

Two things would make a lab study new: real photographs or dent maps registered to the scan grid, and X-ray CT or another independent reference. Ask whether either already exists for a coupon you may use.

## This weekend, with a phone

1. Print or draw a 16 by 16 grid on paper. Mark the top left and number the axes. Put a removable dark dot near a corner. Photograph it straight overhead with the entire grid visible.
2. Pick a different region on a second sheet as the hidden reference. Have a friend keep the reference and tell you whether each requested square is inside. Try to outline it in 24 questions. Move the dot and repeat with a new reference.
3. Film the exercise alongside the browser challenge. Label it a paper demonstration of sampling bias. It does not measure internal damage. A phone supplies a surface image only.

## First instrumented pilot

1. Have lab staff select approved reference coupons and operate the instrument under the lab procedure. Ask for a known feature map from fabrication records or independent characterization. A manufactured insert is a proxy for a defect. Document what it actually represents.
2. Choose a fixed region. Record coupon ID, dimensions, orientation, grid pitch, probe, instrument settings, date, operator and reference source. Photograph with fiducials outside the inspection region. Use the same coordinate convention for every file. Confirm registration at all four corners. Document uncertainty relative to cell size.
3. Request a complete exported C-scan, a map of ultrasonic responses across the surface. Keep raw traces when permitted. Capture repeat scans with repositioning. Do not replace missing readings with zero. Resolve missing cells before replay. The pitch-catch recordings in the app cannot substitute for this grid.
4. With a mentor, choose a scalar such as gated back-wall loss if appropriate to the lab setup. Establish its direction and normalization on separate calibration coupons. Map it into [0,1], larger meaning more suspicious. Freeze the conversion before testing. Use a registered photo and a fixed, documented contrast rule for cue. A simple starting cue is one minus mean grayscale intensity divided by 255 per cell under controlled lighting. Save an untouched image. Repeat the photo at three or more lamp settings without moving the coupon, and record the settings. The surface model was only tested on digitally darkened photos, so this checks whether that result holds with a real camera. For a controlled decoy, overlay a digital mark on a copy only and label that condition simulated.
5. Register the independent reference mask. Predefine a binary rule such as whether the cell center falls within the feature. Have someone else hold the reference until predictions are fixed. Never define truth by thresholding the same echo used as input.
6. Copy data/synthetic_example.csv as a schema only. Replace all 256 rows per coupon. row and col are 1–16 from top left, cue and echo are normalized, reference is 0 or 1. Store one file per coupon and condition. Run `python src/replay.py coupon01.csv coupon02.csv` from the project folder. The script validates the grid, reveals only selected echoes to the algorithm and reports counts plus IoU. It does not control equipment. A complete grid lets each policy face the same specimen.
7. Keep all scans of a specimen together. Separate calibration and evaluation specimens. Compare policies at the same budget, report misses, clean-panel alarms, path length and repeated-run variation. One pair of coupons tests the workflow only. Plan a larger independent study with your mentor before making performance claims. If the synthetic model fails on measured data, preserve that result before retraining.
8. For the demo show the surface photo, predicted map and independent reference in that order. Explain one miss. Record actual acquisition time before claiming efficiency. Never use ARGUS to release hardware for service.
