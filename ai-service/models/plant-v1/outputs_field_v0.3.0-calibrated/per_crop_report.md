# Field evaluation: v0.3.0-calibrated

1291 field photos from `field_test_manifest.csv`, classified like POST /v1/predict (production preprocessing and classifier).

## Overall

| Mode | Accuracy | Macro F1 |
|---|---|---|
| Crop given | 48.4 % | 42.2 % |
| Crop unknown (38 classes compete) | 22.8 % | 18.9 % |

With no crop given, the right crop was found in 46.3 %.

## Crop check and confidence

- Right crop passed, `crop_check` said mismatch: 13.9 % (false alarms).
- Wrong crop passed, `crop_check` said mismatch: 90.9 % (detected).
- Calibration error (crop given): 3.7 %. Lower is better; 0 means the stated confidence matches how often the model is right.
- Status `confident` for 25.3 % of the photos. Accuracy when confident: 72.8 %.

## Per crop

| Crop | Photos | Accuracy (given) | Macro F1 (given) | Accuracy (unknown) |
|---|---|---|---|---|
| apple | 298 | 46.6 % | 34.3 % | 10.4 % |
| corn | 316 | 46.8 % | 44.5 % | 43.4 % |
| grape | 223 | 51.1 % | 57.2 % | 1.8 % |
| pepper | 23 | 78.3 % | 77.6 % | 39.1 % |
| potato | 190 | 59.0 % | 48.5 % | 24.2 % |
| strawberry | 13 | 30.8 % | 29.1 % | 23.1 % |
| tomato | 228 | 39.5 % | 31.4 % | 28.1 % |

Most frequent errors per crop (crop given):

- **apple:** apple_apple_scab read as apple_healthy (60), apple_cedar_apple_rust read as apple_apple_scab (34), apple_cedar_apple_rust read as apple_healthy (24)
- **corn:** corn_common_rust read as corn_cercospora_leaf_spot_gray_leaf_spot (34), corn_northern_leaf_blight read as corn_cercospora_leaf_spot_gray_leaf_spot (30), corn_northern_leaf_blight read as corn_healthy (29)
- **grape:** grape_healthy read as grape_leaf_blight_isariopsis_leaf_spot (52), grape_esca_black_measles read as grape_black_rot (21), grape_black_rot read as grape_leaf_blight_isariopsis_leaf_spot (14)
- **pepper:** pepper_bacterial_spot read as pepper_healthy (5)
- **potato:** potato_healthy read as potato_late_blight (47), potato_late_blight read as potato_early_blight (22), potato_early_blight read as potato_late_blight (5)
- **strawberry:** strawberry_healthy read as strawberry_leaf_scorch (9)
- **tomato:** tomato_septoria_leaf_spot read as tomato_early_blight (22), tomato_healthy read as tomato_late_blight (21), tomato_leaf_mold read as tomato_late_blight (21)

## Per source (crop given)

| Source | Photos | Accuracy | Macro F1 |
|---|---|---|---|
| gvlid | 210 | 51.4 % | 56.3 % |
| maize_sa | 207 | 49.3 % | 40.3 % |
| plant_pathology | 237 | 45.6 % | 40.0 % |
| plantdoc | 200 | 44.0 % | 45.4 % |
| plantdoc_curated | 13 | 61.5 % | 64.3 % |
| plantseg | 189 | 51.8 % | 52.0 % |
| potato_field | 143 | 54.5 % | 51.4 % |
| tomato_pk | 92 | 38.0 % | 32.9 % |

## Weakest classes (crop given)

| Class | Photos | F1 |
|---|---|---|
| apple_black_rot | 2 | 0.0 % |
| tomato_leaf_mold | 26 | 7.1 % |
| tomato_bacterial_spot | 21 | 8.7 % |
| tomato_healthy | 38 | 14.0 % |
| strawberry_healthy | 10 | 18.2 % |
| tomato_tomato_mosaic_virus | 4 | 22.2 % |
| corn_common_rust | 68 | 30.9 % |
| potato_healthy | 64 | 35.4 % |
