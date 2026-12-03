# Field evaluation: v0.2.0-clean

1291 field photos from `field_test_manifest.csv`, classified like POST /v1/predict (production preprocessing and classifier).

## Overall

| Mode | Accuracy | Macro F1 |
|---|---|---|
| Crop given | 41.4 % | 30.7 % |
| Crop unknown (38 classes compete) | 13.0 % | 8.9 % |

With no crop given, the right crop was found in 29.2 %.

## Crop check and confidence

- Right crop passed, `crop_check` said mismatch: 71.4 % (false alarms).
- Wrong crop passed, `crop_check` said mismatch: 94.3 % (detected).
- Calibration error (crop given): 45.9 %. Lower is better; 0 means the stated confidence matches how often the model is right.
- Status `confident` for 89.6 % of the photos. Accuracy when confident: 43.0 %.

## Per crop

| Crop | Photos | Accuracy (given) | Macro F1 (given) | Accuracy (unknown) |
|---|---|---|---|---|
| apple | 298 | 46.6 % | 36.0 % | 2.7 % |
| corn | 316 | 42.4 % | 37.0 % | 36.1 % |
| grape | 223 | 51.6 % | 47.7 % | 0.0 % |
| pepper | 23 | 39.1 % | 36.1 % | 30.4 % |
| potato | 190 | 40.5 % | 41.0 % | 1.6 % |
| strawberry | 13 | 23.1 % | 18.8 % | 23.1 % |
| tomato | 228 | 25.4 % | 16.3 % | 14.5 % |

Most frequent errors per crop (crop given):

- **apple:** apple_cedar_apple_rust read as apple_apple_scab (52), apple_healthy read as apple_apple_scab (41), apple_apple_scab read as apple_healthy (32)
- **corn:** corn_northern_leaf_blight read as corn_healthy (55), corn_cercospora_leaf_spot_gray_leaf_spot read as corn_healthy (31), corn_common_rust read as corn_cercospora_leaf_spot_gray_leaf_spot (26)
- **grape:** grape_healthy read as grape_esca_black_measles (32), grape_esca_black_measles read as grape_black_rot (27), grape_black_rot read as grape_esca_black_measles (23)
- **pepper:** pepper_bacterial_spot read as pepper_healthy (14)
- **potato:** potato_late_blight read as potato_early_blight (70), potato_healthy read as potato_early_blight (30), potato_healthy read as potato_late_blight (11)
- **strawberry:** strawberry_healthy read as strawberry_leaf_scorch (10)
- **tomato:** tomato_healthy read as tomato_late_blight (26), tomato_leaf_mold read as tomato_late_blight (21), tomato_septoria_leaf_spot read as tomato_early_blight (19)

## Per source (crop given)

| Source | Photos | Accuracy | Macro F1 |
|---|---|---|---|
| gvlid | 210 | 52.9 % | 46.8 % |
| maize_sa | 207 | 48.3 % | 36.3 % |
| plant_pathology | 237 | 48.1 % | 43.4 % |
| plantdoc | 200 | 28.0 % | 27.7 % |
| plantdoc_curated | 13 | 53.8 % | 50.0 % |
| plantseg | 189 | 40.7 % | 40.0 % |
| potato_field | 143 | 32.2 % | 46.8 % |
| tomato_pk | 92 | 26.1 % | 19.9 % |

## Weakest classes (crop given)

| Class | Photos | F1 |
|---|---|---|
| strawberry_healthy | 10 | 0.0 % |
| tomato_bacterial_spot | 21 | 0.0 % |
| tomato_leaf_mold | 26 | 0.0 % |
| tomato_tomato_mosaic_virus | 4 | 6.7 % |
| tomato_healthy | 38 | 8.7 % |
| apple_black_rot | 2 | 11.8 % |
| corn_common_rust | 68 | 18.4 % |
| potato_early_blight | 15 | 21.7 % |
