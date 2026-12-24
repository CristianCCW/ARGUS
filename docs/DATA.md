# Data sources and licenses

ARGUS contains no sponsored, restricted or unpublished data. The large archives are not included. What is included is listed here with its source.

| Source | What ARGUS keeps | License |
|---|---|---|
| [Cranfield WP2 coupons](https://doi.org/10.5281/zenodo.4405277), CompInnova project | Back-wall maps, `data/usmaps.npz` and `data/stripmaps.npz` | CC BY 4.0 |
| [Cranfield WP7 stiffened panel](https://doi.org/10.5281/zenodo.4405106), CompInnova project | Back-wall maps, `data/panelmaps.npz` and `data/structmaps.npz` | CC BY 4.0 |
| [Impact dents](https://doi.org/10.1016/j.dib.2022.108462), Hasebe, Higuchi, Yokozeki and Takeda (2022), with maps processed by [Han, Cuong and Thai (2026)](https://doi.org/10.5281/zenodo.24362987) | 18 measurements and a small map per coupon, `data/dents.npz` | CC BY 4.0 |
| [Impacted glass-fiber panels](https://doi.org/10.5281/zenodo.24338325), Castro, Amaral and Castro (2026) | Nine traced damage outlines, `data/glass_outlines.json`, an unchanged copy of the authors' `delamination_traces.json` | CC BY 4.0 |
| [RIAWELC weld X-rays](https://github.com/stefyste/RIAWELC), Totino, Spagnolo and Perri (2022), with the film list from [PRISM-Net](https://github.com/zw0597/PRISM-Net) (CC BY 4.0) | Scores, labels and film per image, no X-ray | Described as "released freely", no license named |
| [X-ray and ultrasound panel](https://doi.org/10.6075/J01C1V8V), Ellison and Kim, UC San Diego | One figure, `figures/xray_match.png` | CC BY 4.0 |
| [KolektorSDD](https://www2.vicos.si/resources/kolektorsdd/), Kolektor Group and ViCoS | Resized test photographs, labels and predictions inside the app | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) |
| [KolektorSDD2](https://www.vicos.si/resources/kolektorsdd2/), Kolektor Group and ViCoS | A few adapted example images in the manuscript and in `figures/benchmark.png`, plus one score per test image in `results/benchmark.csv` | CC BY-NC-SA 4.0 |
| [CrackForest](https://github.com/cuilimeng/CrackForest-dataset), Shi et al. (2016) | Scores only | Noncommercial research |
| [Pitch-catch recordings](https://doi.org/10.5281/zenodo.15353086), Köhler and Schubert, Fraunhofer IKTS (2025) | Two features per recording, `data/signals.csv` | See source record |
| [ResNet-18 ImageNet weights](https://download.pytorch.org/models/resnet18-f37072fd.pth), PyTorch | Nothing, downloaded for training | See PyTorch |

Keep the attribution and the noncommercial, share-alike terms with any copy of the KolektorSDD material, including `ARGUS.html`.

## Papers

- Tabernik, Šela, Skvarč and Skočaj, [Segmentation-based deep-learning approach for surface-defect detection](https://doi.org/10.1007/s10845-019-01476-x) (KolektorSDD).
- Božič, Tabernik and Skočaj, [Mixed supervision for surface-defect detection](https://doi.org/10.1016/j.compind.2021.103459), 2021 (KolektorSDD2).
- Ronneberger, Fischer and Brox, U-Net, 2015. The small network follows this general design.
- He, Zhang, Ren and Sun, Deep residual learning for image recognition, 2016. The benchmark network uses its ResNet-18 as the encoder.
- Fuentes et al., [Bayesian optimization for ultrasonic inspection](https://doi.org/10.1016/j.ymssp.2020.106897), 2020.
- Bryan et al., Active learning for identifying function threshold boundaries, 2005. Edge search follows this idea.

ARGUS does not reproduce the networks in these papers, and it is not a validated aircraft inspection system.
