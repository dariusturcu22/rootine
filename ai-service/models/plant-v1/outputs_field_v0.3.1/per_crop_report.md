# Field evaluation: v0.3.1

1291 field photos from `field_test_manifest.csv`, classified like POST /v1/predict (production preprocessing and classifier).

## Overall

| Mode | Accuracy | Macro F1 |
|---|---|---|
| Crop given | 84.5 % | 77.8 % |
| Crop unknown (38 classes compete) | 79.8 % | 66.2 % |

With no crop given, the right crop was found in 93.9 %.

## Crop check and confidence

- Right crop passed, `crop_check` said mismatch: 1.7 % (false alarms).
- Wrong crop passed, `crop_check` said mismatch: 98.7 % (detected).
- Calibration error (crop given): 3.1 %. Lower is better; 0 means the stated confidence matches how often the model is right.
- Status `confident` for 87.6 % of the photos. Accuracy when confident: 90.6 %.

## Per crop

| Crop | Photos | Accuracy (given) | Macro F1 (given) | Accuracy (unknown) |
|---|---|---|---|---|
| apple | 298 | 89.3 % | 83.8 % | 87.6 % |
| corn | 316 | 73.7 % | 74.0 % | 73.7 % |
| grape | 223 | 97.3 % | 97.4 % | 96.9 % |
| pepper | 23 | 87.0 % | 83.9 % | 56.5 % |
| potato | 190 | 92.1 % | 84.2 % | 78.4 % |
| strawberry | 13 | 92.3 % | 90.2 % | 61.5 % |
| tomato | 228 | 73.7 % | 62.5 % | 65.8 % |

Most frequent errors per crop (crop given):

- **apple:** apple_apple_scab read as apple_healthy (10), apple_apple_scab read as apple_cedar_apple_rust (10), apple_cedar_apple_rust read as apple_apple_scab (5)
- **corn:** corn_northern_leaf_blight read as corn_cercospora_leaf_spot_gray_leaf_spot (19), corn_healthy read as corn_cercospora_leaf_spot_gray_leaf_spot (17), corn_cercospora_leaf_spot_gray_leaf_spot read as corn_northern_leaf_blight (9)
- **grape:** grape_esca_black_measles read as grape_healthy (3), grape_esca_black_measles read as grape_black_rot (1), grape_black_rot read as grape_healthy (1)
- **pepper:** pepper_healthy read as pepper_bacterial_spot (2), pepper_bacterial_spot read as pepper_healthy (1)
- **potato:** potato_early_blight read as potato_late_blight (7), potato_late_blight read as potato_healthy (5), potato_late_blight read as potato_early_blight (2)
- **strawberry:** strawberry_healthy read as strawberry_leaf_scorch (1)
- **tomato:** tomato_bacterial_spot read as tomato_septoria_leaf_spot (8), tomato_septoria_leaf_spot read as tomato_early_blight (5), tomato_septoria_leaf_spot read as tomato_bacterial_spot (5)

## Per source (crop given)

| Source | Photos | Accuracy | Macro F1 |
|---|---|---|---|
| gvlid | 210 | 98.1 % | 98.2 % |
| maize_sa | 207 | 73.0 % | 73.4 % |
| plant_pathology | 237 | 90.7 % | 90.7 % |
| plantdoc | 200 | 75.5 % | 78.2 % |
| plantdoc_curated | 13 | 61.5 % | 75.0 % |
| plantseg | 189 | 78.3 % | 74.1 % |
| potato_field | 143 | 97.2 % | 97.6 % |
| tomato_pk | 92 | 79.3 % | 76.7 % |

## Weakest classes (crop given)

| Class | Photos | F1 |
|---|---|---|
| tomato_tomato_mosaic_virus | 4 | 0.0 % |
| tomato_bacterial_spot | 21 | 30.3 % |
| potato_early_blight | 15 | 64.0 % |
| apple_black_rot | 2 | 66.7 % |
| corn_healthy | 61 | 69.1 % |
| corn_cercospora_leaf_spot_gray_leaf_spot | 94 | 69.9 % |
| tomato_early_blight | 30 | 71.0 % |
| tomato_septoria_leaf_spot | 44 | 71.9 % |
