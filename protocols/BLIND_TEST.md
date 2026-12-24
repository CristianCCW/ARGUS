# Blind test protocol

Written 2026-12-21 20:32 EST, before any KolektorSDD2 image was opened.

**Question.** Does the frozen ARGUS 3 model work on a different product it never saw in training, validation or development?

**Data.** Official KolektorSDD2 test split (110 defective and 894 clean images according to its web page). Every image is scored. None are removed.

**Frozen models.**
- U-Net: unet.pt, SHA-256 37a7fb7fc6da1b52282935951eca633561db80af7314b3f5bbb16aa8cd720ad9, cutoff 250/255.
- Extra Trees: vision.joblib, SHA-256 b963a9c869f844707dc0795b3f9d31b3be95737871f85ed091dff60e1362c9dd, cutoff 223/255.

**Processing.** Identical to KolektorSDD: grayscale, resize to 160 x 400, box-averaged masks thresholded at 64/255.

**Primary result.** Pooled pixel IoU of the U-Net over the whole test split, with a 95% bootstrap interval from resampling images 2,000 times.

**Secondary results.** Extra Trees IoU, precision, recall, and image-level average precision and AUROC using the highest pixel score in each image.

**Phase 1** is scored once and reported whatever it shows. No cutoff, model or preprocessing changes follow from it.

**Phase 2** is a separate question: how much does local training data help? The same lighting recipe is trained on the KolektorSDD training parts plus the official KolektorSDD2 training split, with every fifth KolektorSDD2 training image held out for validation. Seeds 38, 1 and 2. Half of the crops come from each dataset, with 48 batches per epoch. Validation uses every defective view and every fourth clean view. Epoch and cutoff are chosen on both validation sets pooled over three exposures. The average of three seeds is reported on both test sets, scored once.

**Known limit.** The KolektorSDD2 archive does not identify physical parts, so image resampling may understate uncertainty.
