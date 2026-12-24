# First look at one X-ray panel

Written 2026-12-21, after opening panel TC-24-31-1 (UC San Diego, [10.6075/J01C1V8V](https://doi.org/10.6075/J01C1V8V), CC BY 4.0). **No scan strategy has been run on it.** The locked rules in [XRAY_TEST.md](XRAY_TEST.md) are unchanged. This is a check of one panel, not a result about the scan strategies.

## What was done
1. Cracks were found in 374 X-ray slices and projected through the depth. The threshold was chosen from the X-ray alone, before the ultrasound file was opened.
2. Ultrasound damage is back-wall echo loss above 0.5, as in the coupon study.
3. Orientation: the fiber direction at each depth reads 0/45/90/-45 in the X-ray, matching the documented layup, and the same order appears in the ultrasound. That leaves two positions half a turn apart. Matching the depth of each delamination picked one (score 1.15 against 0.58).

## What it shows
- The two damage outlines overlap by 0.90 IoU: 574 mm² in X-ray and 600 mm² in ultrasound. With looser and stricter X-ray thresholds it is 0.90 and 0.84.
- **The X-ray scale is not documented in the files used and was fitted here**, by maximizing that overlap (0.01625 mm per pixel). The sizes therefore agree partly by construction. The shape is the real evidence. At 0.015 or 0.018 mm the overlap is 0.82.
- Other clues to the scale disagree. Assuming a typical 0.19 mm ply, and assuming a common glass cloth, both give about 0.014 mm. Matching delamination depths rules out 0.015 and below but does not fix an upper limit.

## What it means for the locked test
- It needs six panels. One is available.
- At the fitted scale the X-ray covers about 38 x 31 mm. The locked windows are 32 x 32 mm, so they do not quite fit. If the other panels are the same, the rules need a dated amendment before any strategy runs.

The scripts are in src/xray_prep. Only their layout has changed since they were run from the project folder. They read a work/ucsd folder and are kept as a record, not as a polished tool. utload.py also needs h5py.
