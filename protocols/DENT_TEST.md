# Dent protocol: can the surface tell you how far the damage goes?

Written 2026-12-21 21:34 EST. No 24-ply damage value or dent map had been viewed. Specimen counts per laminate were known.

**Question.** Given a measured dent, how large is the hidden damage, and does the full dent shape predict it better than dent depth alone?

**Data.** Impacted T800S/3900-2B carbon-fiber coupons. Internal damage area comes from ultrasonic C-scans. Measurements by Hasebe, Higuchi, Yokozeki and Takeda (Mendeley Data, CC BY 4.0), with dent maps processed by Han, Cuong and Thai (doi.org/10.5281/zenodo.24362987, CC BY 4.0). Damage is one area per coupon, not a map, so the target is the radius of a circle with that area.

**Development.** 168 coupons with 8 and 16 plies, cross-ply and quasi-isotropic. All model choices were made here, by holding out whole laminates or whole thicknesses.

**Test.** All 24-ply coupons with a dent map and a damage area. Scored once.

**Inputs.** Dent map and plate thickness only. Impact energy and impactor shape are not used, because an inspector would not know them.

- *No dent information:* average radius, scaled with the square root of thickness.
- *Depth:* maximum dent depth, Gaussian process.
- *Shape:* depth, volume, widths, slopes and the radial height profile.

**Question A, new thickness.** Train on the 168 thin coupons, predict the 24-ply ones. Shape uses ridge regression, the best shape model on unseen thicknesses. On development data shape did not beat depth here (2.29 against 1.99 mm error), so no gain is expected.

**Question B, familiar thickness, new layup.** Add the 24-ply cross-ply coupons to training and predict the quasi-isotropic ones, then the reverse. Shape uses a Gaussian process. On development data shape was better (1.15 against 1.56 mm).

**Score.** Mean absolute error of the radius in mm. Shape counts as better only if the 95% interval of the paired difference excludes zero, resampling coupons within each laminate.

**Safety margin.** An upper radius meant to cover the hidden damage for 90% of coupons, from held-out development errors. Its actual coverage on the test coupons is reported. It assumes round, centered damage, which real delaminations are not.
