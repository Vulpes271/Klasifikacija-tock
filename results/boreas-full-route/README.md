# Boreas localization results

Fixed 3D map from `boreas-2020-11-26-13-58` (714 scans, 1,579,152 map points); independent traversal `boreas-2021-01-26-11-22` (7.934 km, 1,412.77 s).

Success requires translation error ≤0.5 m and rotation error ≤5°. Missing poses count as failures. RMSE is calculated over emitted poses.

| Scan rate | Success | Missing poses | Translation RMSE |
|---|---:|---:|---:|
| ~1 Hz | 1293/1364 (94.79%) | 7 | 1.921 m |
| 1.93 Hz | 2727/2727 (100%) | 0 | 0.176 m |

Both runs use the same fixed map and coarse starting area. The denser test includes the original 1,364 timestamps and 1,363 additional native scans. It covers the full time span, sampling 20.02% of the 13,624 native scans. In three targeted windows, dense LiDAR odometry yielded 88/88 successful poses, versus 25/88 originally, including three common starting anchors. The 24-image prompt comparison uses 141 curated reference regions. The conservative prompt agrees on 128/141 (90.78%); the original agrees on 83/141 (58.87%). Query-only filtering of movable points left local registration success at 9/24 in each condition. All-route localization is geometric. These measurements concern this one traversal pair and the specified diagnostic subsets.

## Files

- `lokalizacija.csv`: route-level metrics.
- `gostota.csv`: controlled odometry-density experiment.
- `prompti.csv`, `registracija-prompti.csv`: diagnostic prompt and registration comparison.
- `pokritost.json`: coverage, counts and artifact checksums.
- Map and error PNGs: actual trajectory and diagnostic results.

## Data attribution

K. Burnett et al., *Boreas: A multi-season autonomous driving dataset*, IJRR (2023), [DOI](https://doi.org/10.1177/02783649231160195). Source: [AWS Open Data](https://registry.opendata.aws/boreas/), [Boreas devkit and calibration documentation](https://github.com/utiasASRL/pyboreas/blob/master/DATA_REFERENCE.md). The source data are licensed [CC BY 4.0](https://github.com/utiasASRL/pyboreas/blob/master/DATA_LICENSE.md). Data accessed 17–20 December 2026; derived results use subsampling, voxelization, registration, projection and plotting.
