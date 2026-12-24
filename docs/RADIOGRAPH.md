# Weld X-rays: a label-blinded transfer test

**Result.** The unchanged ARGUS 10 U-Net ranked 2,443 previously unused weld radiographs with ROC AUC 0.8243, above the locally specified target of 0.70. A randomly selected defective image scored higher than a randomly selected clean one about 82% of the time, counting ties as half. This is a ranking measure. The saved pixel cutoff missed most defective images.

**Reality check, added in ARGUS 12.** After the labels were known I scored three measures that need no AI. The contrast of the image (standard deviation of its gray values) reached 0.925, fine detail 0.861 and brightness 0.548. A plain number beats the network, and resampling the 28 films gives its lead a 95% interval of +0.043 to +0.154. So this result is not evidence that the network understands welds. The measures are in [src/xray_baseline.py](../src/xray_baseline.py) and [results/xray_baseline.json](../results/xray_baseline.json).

| Metric | Value |
|---|---:|
| Source test images | 2,443 |
| Labeled defective / clean | 1,843 / 600 |
| Average precision / positive prevalence | 94.70% / 75.44% |
| Flagged defective / missed | 495 / 1,348 |
| Flagged clean / unflagged clean | 0 / 600 |
| Defective images flagged at 250/255 | 26.86% |

The image score is the mean of the 640 highest 8-bit model outputs divided by 255. The separate flag rule asks whether any pixel reached 250/255. That threshold was chosen on the original factory validation set for pixel segmentation, not weld triage. Neither score was recalibrated. A good ranking and low recall can coexist because ranking depends on relative scores while a flag uses an absolute cutoff.

## What was blind?

The test used only the testing folder at [RIAWELC revision d53d3da](https://github.com/stefyste/RIAWELC/tree/d53d3daf28ed3901f9db89764c030d19ced7696d). The folder structure, filenames, classes and count were visible before inference. No radiograph was visually inspected or used for training. The staging program converted images to anonymous grayscale arrays and saved a separate key. The predictor received content IDs and arrays only. No duplicate grayscale image hashes were found. All 2,443 files were retained. No parameter searches or reranking followed scoring.

The [protocol](../protocols/RADIOGRAPH.md), predictor, checkpoint and preprocessing were fingerprinted locally before inference. Predictions were written and SHA-256 checked before the label join. The model file matched release 10 byte for byte. This is procedural blinding within one workspace. No independent custodian, external timestamp or physical specimen split was established. After evaluation the anonymous label key was included for auditing. The same image set cannot be described as fresh for future models.

The image model comes from ARGUS 10. The top-1% aggregation and any-pixel check were specified for this test. Per-folder AUC against all clean images was 0.784 for Difetto1, 0.887 for Difetto2 and 0.804 for Difetto4. The interactive capacity curve is post-test exploration. It groups tied scores, so a requested percentage can include extra images. It is not a recommended operating point.

## Scope and limits

These are weld radiographs with image labels. They provide no pixel masks, CT depth or paired ultrasound. Shared welds, acquisition settings, crop position or preprocessing artifacts could explain some separation. There is no claim of independent welds, aircraft readiness, localization accuracy or safety. The model missed 1,348 labeled defective images under the saved cutoff. The results cannot support automated clearance.

The [paired CT protocol](../protocols/XRAY_TEST.md) is a separate study and has not been scored. The already viewed UCSD panel TC-24-31-1 cannot be part of a fresh test. A dated [amendment](../protocols/XRAY_AMENDMENT.md) locks how the other five panels of the [UCSD collection](https://doi.org/10.6075/J01C1V8V) will be read and scored.

## Audit

Run from the project directory with the documented Python environment.

    python -m pytest -q tests/test_radiograph.py

The tests independently recompute the AUC using all positive-negative pairs, check the confusion matrix and calculate average precision from the saved curve. The packaged [predictions](../results/radiograph.csv), [anonymous labels](../results/radiograph_labels.csv), [metrics](../results/radiograph.json) and [input hashes](../protocols/radiograph.lock.json) are provided. Grayscale arrays and original images are not bundled.

For a reproduction only, download the 19 RAR parts from the pinned source and extract the testing folder with a multipart-aware extractor. Use a separate scratch directory and a fresh copy of the project without the previous results/radiograph.json. The score command refuses to overwrite a completed result. No need to touch the archived release.

    python src/radiograph.py stage "path/to/DB - Copy/testing" scratch
    python src/radiograph.py infer scratch/blind scratch/predictions.csv
    python src/radiograph.py score scratch/predictions.csv scratch/key.json
    python src/xray_baseline.py scratch/blind

The local environment used Python 3.12 on CPU with the release dependencies. Check the prediction digest against results/radiograph.sha256. The CSV uses CRLF line endings. Keep the original bytes for exact verification.

## Credit

Benito Totino, Fanny Spagnolo and Stefania Perri, RIAWELC: A Novel Dataset of Radiographic Images for Automatic Weld Defects Classification, ICMECE 2022. Stefania Perri, Fanny Spagnolo, Fabio Frustaci and Pasquale Corsonello, Welding Defects Classification Through a Convolutional Neural Network, Manufacturing Letters. See the [authors' dataset and citation guidance](https://github.com/stefyste/RIAWELC).
