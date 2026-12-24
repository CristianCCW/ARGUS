# Stiffened panel protocol

Written 2026-12-21 21:46 EST. Scans of sites D1, D6 and D7 had been viewed to build the damage map. No other site had been viewed, and no scan strategy had been run on this panel.

**Question.** Does edge search still beat a regular grid on a curved, stiffened demonstrator panel, where thickness changes and stiffener flanges confuse the reading?

**Data.** Cranfield University, CompInnova project, CC BY 4.0, doi.org/10.5281/zenodo.4405106. Barely visible impact damage, 10 MHz phased array. Eleven of the 13 marked sites were scanned. Site D4 was scanned again three times the next day with the panel in other orientations.

**Reading.** Back-wall echo loss of each beam relative to the median beam at the same scan position, with the gate following the local thickness. Lines where the whole back wall vanishes at a flange edge are set to zero loss.

**Reference.** Loss above 0.5, holes filled, regions under 10 mm² or touching the first or last three beams removed. D4 is graded against the majority of its three later scans, aligned by translation. Every other site is graded against its own complete scan, which is easier and not independent.

**Mappable sites.** A site counts only if this automatic rule leaves a damaged region and 40 valid windows can be drawn for each cue. The others are named and reported as not mappable. D6 and D7 share one scan and count as one development site, reported separately.

**Strategies.** Unchanged from the coupon study (ultrasound.py and ussettings.json, checked by SHA-256). Windows, cues and scoring as in xray.py: 40 windows of 32 mm per site and cue, 24 of 256 readings.

**Result rule.** Edge search holds up if it beats the regular grid on every mappable test site when there are five or fewer. With six or more, the 95% interval over sites must be above zero with at most one loss. Scored once, reported whatever it shows. One panel cannot support a general claim.
