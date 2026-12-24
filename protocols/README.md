# Protocols

Each file states a question, the data, the scoring rule and the known limits, and was written before that test was scored.

| Protocol | Question | Outcome |
|---|---|---|
| [BLIND_TEST](BLIND_TEST.md) | Does the surface model work on a product it never saw? | No |
| [ULTRASOUND_TEST](ULTRASOUND_TEST.md) | Which scan strategy finds impact damage with few readings? | Edge search did best. ARGUS Trust, the planned main strategy, did not beat it |
| [DENT_TEST](DENT_TEST.md) | Does a dent's shape reveal hidden damage? | Yes at a familiar plate thickness, no at a new one |
| [GLASS_TEST](GLASS_TEST.md) | Does edge search win on another lab's glass-fiber damage, with simulated readings? | Yes: +0.040, on 9 of 9 panels |
| [PANEL_TEST](PANEL_TEST.md) | Does edge search still win on a stiffened panel? | Not confirmed |
| [STRUCTURE_TEST](STRUCTURE_TEST.md) | Does the new echo reading work better beside stiffeners? | Yes, modestly |
| [BENCHMARK_TEST](BENCHMARK_TEST.md) | How close is ARGUS to published work on KolektorSDD2? | About level: 95.3% average precision against 95.4%, on test images scored before with other models |
| [RADIOGRAPH](RADIOGRAPH.md) | Does the surface model rank weld X-rays it never saw? | Yes, but plain image contrast ranks them better |
| [TRAVEL_TEST](TRAVEL_TEST.md) | Does edge search still win when probe travel counts? Not blind: these coupons had been scored before | No. Positive on average, but on four of six coupons where the rule needed five |
| [XRAY_TEST](XRAY_TEST.md), changed by [XRAY_AMENDMENT](XRAY_AMENDMENT.md) | Does edge search win when X-ray is the judge? | Not run. The five test panels have not been opened |

[XRAY_NOTES](XRAY_NOTES.md) describes the comparison of X-ray and ultrasound on one panel. [XRAY_REHEARSAL](XRAY_REHEARSAL.md) shows that the blind X-ray program reads that panel correctly, and what could still go wrong.

**How the locks work.** [fingerprints.txt](fingerprints.txt) lists the SHA-256 of each rule file, program and dataset with the time it was locked. The programs in `locked/` are the exact originals, kept in their first compact style and using the flat folder names of that time. The versions in `src/` were reformatted for reading. `tests/test_protocols.py` confirms that both hold the same program, apart from layout, comments, imports and folder names.

The times come from my own log. No third party witnessed them.
