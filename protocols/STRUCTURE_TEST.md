# Stiffener edge protocol

Written 2026-12-21 22:08 EST, before the new reading or any seeded damage was run on a test site.

**Why.** In the first panel test the back-wall gate searched samples 85 to 230. Beside a stiffener flange no wall comes back, so the gate locked onto ringing from the front surface at sample 85 and compared noise with noise.

**The new reading** (structure.py). The wall is searched only at depths where the skin or flange can end. Each beam is shifted to follow slanted edges. Lines whose median wall is below 0.27 of normal are marked unreadable instead of guessed. Settings were chosen on scans D1 and D6/D7 only, including slanted copies, with seeded damage.

**This is a second look.** The old damage maps and strategy scores of the eight test sites had already been seen, and they motivated this work. Nothing here is a blind test.

**Primary: seeded damage.** Ellipses 7 to 16 mm across are added to the real scans of D2, D3, D4, D8, D9, D11, D12 and D13: the wall is weakened by 90% and an echo is added at a random depth. For each site, 12 random draws, each with one seed within 4 mm of an edge, one in open skin or flange, and one imitating a flange peeled off the skin. Seeds avoid the largest region either reading maps in the unchanged scan. Scored within 32 mm of the seed.

**Result rule.** The fix works if edge-seed IoU, new minus old, has a 95% bootstrap interval over sites above zero, improves on at least seven of eight sites, and open-area IoU does not fall by more than 0.05 on average.

**Secondary, no pass or fail.** Seeds imitating peeling, false area, share of each scan marked unreadable, mapped area per site, agreement between the four separate scans of D4, and the frozen scan strategies rerun on the new maps with the settings and rules of PANEL_TEST.md. Unreadable cells count as undamaged there, as weak lines did before.

**Limits known now.** Seeded damage is a simplified model made by the same person who wrote the reading. Real damage hidden in an unreadable strip stays hidden.
