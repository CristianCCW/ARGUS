# Published benchmark protocol

Written 2026-12-21 22:19 EST, before any network described here was trained.

**Question.** How close does ARGUS get to published work on the official KolektorSDD2 split, and how much does starting from pretrained weights matter?

**This test split is not fresh.** It was scored once in BLIND_TEST.md phase 1 and again in phase 2. Those results motivated this work. No image, map or per-image score from it was used to choose anything here.

**Network.** A ResNet-18 encoder starting from the official ImageNet weights (SHA-256 begins f37072fd) with a small decoder. Colour images at 640 x 224. Recipe in benchmark.py: 10 epochs, equal numbers of defective and clean images, flips and mild brightness, contrast and noise changes.

**Choices.** Trained on the official training split only, with every fifth image held out, the same rule as before. Epoch, pixel cutoff, image score and image cutoff are chosen on that held-out fifth. No retraining on the full split.

**Runs.** Seeds 38, 1 and 2 from pretrained weights. Seed 38 again from random weights, to separate the effect of pretraining from the effect of a larger network.

**Primary result.** Image-level average precision on the 1,004 test images, mean of the three pretrained seeds. The published fully supervised result is 95.4% (Bozic, Tabernik and Skocaj, 2021, section 5.3). It is a reference point, not a claim to beat. The authors trained on the full split with their own network.

**Secondary results.** Pooled pixel IoU on the same 160 x 400 grid as every earlier surface result (26.1% for the small network trained on both products), AUROC, missed defects and false alarms at the held-out cutoff.

Scored once. Reported whatever it shows.
