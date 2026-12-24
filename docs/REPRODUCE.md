# Reproduce the work

Use Python 3.12 in a fresh environment, and run everything from the project folder.

    python -m pip install -r requirements.txt -r requirements-dev.txt

## Check it

    pytest

The suite needs no downloads. It recomputes a sample of the published scores from the included data, checks that no strategy uses a reading it has not taken, confirms that the locked rules and programs are unchanged, and compares the browser with Python pixel by pixel. The browser tests need Chrome, and one needs Node. Without them those tests are skipped, not failed.

## Rebuild the app

    python src/assemble.py

The pages, styles and scripts are in `app/`. `ARGUS.html` is generated, so edit `app/` instead.

## Rerun the studies

Each study downloads one archive. The programs marked "once" refuse to run while their result file exists.

**Ultrasound coupons.** Dataset_WP2_cranfield.zip, 391 MB, [Zenodo](https://doi.org/10.5281/zenodo.4405277). The derived maps are included, so the first line is optional.

    python src/ultrasound.py maps Dataset_WP2_cranfield.zip
    python src/ultrasound.py develop
    python src/ultrasound.py test                              once
    python src/scanview.py

**Review checks.** Exploratory, on coupons already scored. The first line is optional.

    python src/review.py strip Dataset_WP2_cranfield.zip
    python src/review.py

**Travel-aware search.** No download needed.

    python src/travel.py develop
    python src/travel.py test                                  once

**Glass-fiber panels.** `delamination_traces.json`, 73 KB, from [Zenodo](https://doi.org/10.5281/zenodo.24338325). An unchanged copy is in `data/glass_outlines.json`.

    python src/glass.py rehearse                               invented shapes only
    python src/glass.py run data/glass_outlines.json           once
    python src/glassview.py

**Stiffened panel.** Dataset_WP7_Cranfield.zip, 237 MB, [Zenodo](https://doi.org/10.5281/zenodo.4405106).

    python src/panel.py maps Dataset_WP7_Cranfield.zip
    python src/panel.py test                                   once
    python src/structest.py Dataset_WP7_Cranfield.zip          once
    python src/structfig.py

**Dents.** UAV_CAI_screening_v1.zip, 186 MB, [Zenodo](https://doi.org/10.5281/zenodo.24362987). The measurements are included, so the first line is optional.

    python src/dent.py features UAV_CAI_screening_v1.zip
    python src/dent.py test                                    once
    python src/dentview.py

**Surface models.** The fine-annotation KolektorSDD archive from [ViCoS](https://www2.vicos.si/resources/kolektorsdd/), and [CrackForest](https://github.com/cuilimeng/CrackForest-dataset) as a ZIP. Keep both zipped.

    python src/vision.py KolektorSDD.zip
    python src/export.py KolektorSDD.zip
    python src/robust.py train KolektorSDD.zip plain 38 runs   repeat for plain and robust, seeds 38, 1 and 2
    python src/robust.py report KolektorSDD.zip CrackForest.zip runs
    python src/stress.py trees KolektorSDD.zip CrackForest.zip models/vision.joblib
    python src/stress.py net KolektorSDD.zip CrackForest.zip
    python src/kernels.py
    python src/ablate.py KolektorSDD.zip

**New product.** KolektorSDD2.zip, 853 MB, [ViCoS](https://www.vicos.si/resources/kolektorsdd2/).

    python src/blind.py score KolektorSDD2.zip models/vision.joblib                 once
    python src/combine.py train KolektorSDD.zip KolektorSDD2.zip 38 runs2           repeat for seeds 1 and 2
    python src/combine.py report KolektorSDD.zip KolektorSDD2.zip runs2

**Published benchmark.** The same archive, plus the [ResNet-18 weights](https://download.pytorch.org/models/resnet18-f37072fd.pth).

    python src/benchmark.py cache KolektorSDD2.zip cache/
    python src/benchmark.py train cache/ resnet18-f37072fd.pth 38 runs3/            repeat for seeds 1 and 2
    python src/benchmark.py train cache/ scratch 38 runs3/
    python src/benchmark.py score cache/ runs3/ results/benchmark.json              once
    python src/benchfig.py cache/ runs3/

**Weld X-rays.** The steps are in [RADIOGRAPH.md](RADIOGRAPH.md). The intervals over films need `riawelc_manifest.csv` from [PRISM-Net](https://github.com/zw0597/PRISM-Net). The scores are included, so the first line is optional.

    python src/weld.py predict path/to/testing riawelc_manifest.csv
    python src/weld.py

**Blind X-ray test on hold.** Read the [scan timing issue](../protocols/XRAY_REHEARSAL.md#why-the-five-panel-run-is-on-hold) before collecting files. The listed TIFF archives alone do not establish compatible acquisition times. The rules are [XRAY_TEST.md](../protocols/XRAY_TEST.md) with [XRAY_AMENDMENT.md](../protocols/XRAY_AMENDMENT.md). Do not open, unzip or look at the files of the five test panels. From each UC San Diego page, download only the ultrasonic archive and the X-ray image stack, and keep them all in one folder as `.tar` files.

| Panel | Ultrasonic | X-ray image stack |
|---|---|---|
| [TC-24-31-1](https://library.ucsd.edu/dc/object/bb6046219p), rehearsal only | `bb6046219p_4_1.tar`, 189 MB | `bb6046219p_5_1.tar`, 1.56 GB |
| [TC-24-31-2](https://library.ucsd.edu/dc/object/bb02099887) | `bb02099887_4_1.tar`, 185 MB | `bb02099887_5_1.tar`, 4.43 GB |
| [TC-24-32-1](https://library.ucsd.edu/dc/object/bb1779969g) | `bb1779969g_4_1.tar`, 186 MB | `bb1779969g_5_1.tar`, 4.2 GB |
| [TC-24-32-2](https://library.ucsd.edu/dc/object/bb2053008p) | `bb2053008p_4_1.tar`, 186 MB | `bb2053008p_5_1.tar`, 4.13 GB |
| [TC-24-33-1](https://library.ucsd.edu/dc/object/bb6216868t) | `bb6216868t_3_1.tar`, 200 MB | `bb6216868t_4_1.tar`, 26.7 GB |
| [TC-24-33-2](https://library.ucsd.edu/dc/object/bb5227101n) | `bb5227101n_3_1.tar`, 199 MB | `bb5227101n_4_1.tar`, 9.19 GB |

The project file of TC-24-31-1, `bb6046219p_6_1.tar` (38.8 GB), is optional and may state the X-ray scale. On Windows, `XRAY_STEP_1.bat` runs the first two lines. They have already passed on TC-24-31-1, and [XRAY_REHEARSAL.md](../protocols/XRAY_REHEARSAL.md) lists what could still go wrong. The five test panels are about 50 GB.

    python src/xray_blind.py inventory FOLDER
    python src/xray_blind.py rehearse FOLDER
    python src/xray_blind.py run FOLDER                        once

## Paper and video

    python src/browser.py hologram figures/overview.png
    python src/browser.py aircraft work_folder/jet.png
    python src/demo.py work_folder path/to/ffmpeg
    python src/paper.py work_folder                            then print paper/manuscript.html to PDF

Only load `.joblib` or `.pt` files you trained yourself or trust.

## Where things are

| Program | Job |
|---|---|
| `ultrasound.py`, `scanview.py`, `scanfig.py` | Scan strategies on coupons, their app data and the README picture |
| `glass.py`, `glassview.py` | Scan strategies on traced glass-fiber damage, and their app data |
| `sensitivity.py`, `distance.py`, `time_budget.py` | Leave-one-out checks, probe travel and modeled time |
| `travel.py` | Edge search that counts its own travel |
| `review.py` | Calibration, window draws, exact tests and misses by defect size |
| `radiograph.py`, `weld.py`, `xray_baseline.py` | Weld X-rays, intervals over films and the comparison without AI |
| `panel.py`, `structure.py`, `seed.py`, `structest.py`, `structfig.py` | Stiffened panel and the echo-reading fix |
| `dent.py`, `dentview.py` | Hidden damage from a dent, and its app data |
| `vision.py`, `export.py`, `neural.py`, `robust.py`, `stress.py`, `ablate.py`, `kernels.py` | Surface models, training studies and browser export |
| `blind.py`, `combine.py`, `benchmark.py`, `benchfig.py` | New product, joint training, published benchmark |
| `xray_blind.py` | The amended blind X-ray test |
| `xray.py`, `xray_prep/` | First version of that test, and the one-panel comparison as it was run |
| `build.py`, `replay.py` | Simulated scan challenge, and replay of your own grid from a CSV file |
| `assemble.py`, `browser.py`, `paper.py`, `demo.py` | App, tests, manuscript and video |
