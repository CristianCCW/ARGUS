# RIAWELC | Label-blinded transfer protocol

Frozen locally before inference, after seeing source documentation, filenames, class folder names and the test file count. The original ARGUS 10 CT study remains unchanged. This separate test addresses radiographic image discrimination only.

Source: https://github.com/stefyste/RIAWELC at d53d3daf28ed3901f9db89764c030d19ced7696d. Include every PNG under testing (2,443). No training, validation or visual inspection of these images. No exclusions. Stop if files are missing, unreadable or duplicated by pixel content. NoDifetto is negative and all three Difetto folders are positive. Images are the unit. Dependence between crops is unknown, so do not claim independent specimens or population confidence intervals.

Question: Does the frozen ARGUS 10 surface U-Net rank defective weld radiographs above clean ones? Primary endpoint: image ROC AUC, higher scores indicate defect. AUC at least 0.70 is the prespecified descriptive target for useful separation in this experiment. It is not a safety or deployment threshold. Report the direction as-is even below 0.50. Secondary: average precision vs positive prevalence, class-wise AUC against all negatives, and confusion counts when any pixel passes the saved model cutoff. No threshold selection, score reversal, tuning, retraining, image rotation or contrast adjustment.

Use the released Python grayscale Lanczos resize to 160 x 400 and saved 8-bit prediction. Define image score as the mean of the largest 640 pixel scores divided by 255 (top 1 percent). This pooling rule is new, fixed before scoring. No radiographic segmentation masks are provided. Mask accuracy and probe planning cannot be inferred.

Separate staging, prediction and scoring processes. Staging creates opaque IDs from grayscale content, strips names and withholds the key. Prediction receives only arrays and IDs. Save and hash predictions before scoring can join the key. Record the archive revision, protocol, program and model hashes. No external preregistration or independent data custodian. Report every completed result. No public redistribution of the radiographs.
