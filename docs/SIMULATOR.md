# The simulated scan challenge

The first version of ARGUS asked whether a misleading surface cue wastes ultrasound readings, using simulated panels. It is still in the app under **Challenge**. The measured studies in [RESULTS.md](RESULTS.md) replaced it as evidence.

## A 60-second interview experiment

1. Open **Challenge**. Leave Misleading / Panel 01 selected. Choose Camera, then 24 scans. Reveal the reference mask. Pink outlines mark simulated damage. The camera chases a decoy and gets zero overlap.
2. Change only the policy to Adaptive. The same panel now scores 0.625 (10 true positive cells, 6 missed, 0 false positives). Try Coverage too. Rotate the 3D score plot. Height represents model score, never physical depth.
3. Open the benchmark. Camera wins on average with aligned cues. Adaptive is stronger when cues mislead but still misses substantial damage. Show a failure as well as the success. For a blind manual round, switch panels, select Manual and leave the mask hidden until probe 24.
4. Open **Signals**. Explain why measurement repeatability and defect detection are separate experiments.

## Evidence

The simulator draws one elliptical mask or an empty panel. It creates a noisy Gaussian surface cue near the defect, absent, or placed in the opposite quadrant. Clean panels have a decoy. The echo is a clipped scalar with a simulated defect response, noise and panel offset. Neither channel is a raw image or a wave propagation simulation. A 16 by 16 grid represents one coupon, a small material specimen. There is no aircraft CAD model or damage growth forecast.

The same logistic regression fits all three policies on 360 synthetic panels, seeds 0–359, with variable budgets. Inputs are surface cue, nearest measured echo, distance, distance-weighted nearest echo and a weighted sum of nearby echo deviations. Scores are uncalibrated. Threshold is 0.5. Unobserved echoes are excluded from features and routing. The browser replays precomputed paths and runs the fitted model locally. Manual routes may differ from training. The reference is available in the local file for scoring, so the challenge is honor-based.

Coverage maximizes distance to visited points. Camera adds a surface bonus to capped spacing. Adaptive periodically chooses coverage and otherwise balances spacing, surface cue and proximity to strong measured echoes. See [src/build.py](../src/build.py) for exact equations and tie handling. All receive 24 readings for the benchmark. Travel, setup and coupling costs are omitted. Fewer readings do not imply equivalent time savings.

Development explored seeds 1000–1119. The reported evaluation uses seeds 5000–5119 under each scenario. The same seeds pair conditions, so these are 120 base draws, not 480 independent specimens. IoU = intersection / union of predicted and reference masks, averaged across damaged panels. Clean panels use any false alarm per panel. Percentile intervals use 2,000 resamples of paired panel differences. They omit training variation and real-world shift. Zero observed errors cannot establish zero risk. The synthetic central defect distribution and row-order tie breaking can disadvantage coverage. Future comparisons should include random starts, regular lattices, multiple defects, edge defects and travel cost.

## Measured signal study

Bernd Köhler and Frank Schubert, Fraunhofer IKTS (2025), [Zenodo dataset](https://doi.org/10.5281/zenodo.15353086). Derived features in data/signals.csv retain archive paths. The original research concerns limitations of sideband peak counting. This separate descriptive analysis subtracts each trace mean, computes RMS and finds the largest Hann-windowed FFT bin. The plot uses only the two matching ten-repeat groups. Sample standard deviation divided by mean RMS was 0.486% with unchanged supports and 0.557% with changed supports. No causal claim, spatial localization or physical validation follows. Check source terms and institutional clearance before external publication.

## Related work and contribution

- [Chan, UC San Diego](https://github.com/jessica-chan-5/ultrasonic-c-scan-segmentation-for-composites) segments composite C-scans and reconstructs damage.
- [CAD-native digital twins](https://doi.org/10.2478/fas-2024-0012) already map inspection data to geometry.
- [Fuentes et al. (2020)](https://doi.org/10.1016/j.ymssp.2020.106897) already used Bayesian optimization to choose ultrasonic scan positions on a carbon-fiber wing panel.
- [Adaptive Lamb wave sampling](https://doi.org/10.1016/j.ultras.2026.107972) optimizes sparse wavefield sampling.

ARGUS is an independently implemented teaching experiment combining a deliberately misleading surface cue, a fixed reading budget, human takeover and matched replay. These precedents rule out broad novelty claims. This is a targeted search, not a patent or name clearance. No code from those projects was incorporated.
