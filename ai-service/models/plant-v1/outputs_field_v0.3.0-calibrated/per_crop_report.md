# Field evaluation: v0.3.0-calibrated

992 field photos from `field_test_manifest.csv`, classified like POST /v1/predict (production preprocessing and classifier).

## Overall

| Mode | Accuracy | Macro F1 |
|---|---|---|
| Crop given | 45.1 % | 39.8 % |
| Crop unknown (38 classes compete) | 16.5 % | 15.0 % |

With no crop given, the right crop was found in 37.2 %.

## Crop check and confidence

- Right crop passed, `crop_check` said mismatch: 13.7 % (false alarms).
- Wrong crop passed, `crop_check` said mismatch: 86.8 % (detected).
- Calibration error (crop given): 5.5 %. Lower is better; 0 means the stated confidence matches how often the model is right.
- Status `confident` for 22.6 % of the photos. Accuracy when confident: 69.2 %.

## Per crop

| Crop | Photos | Accuracy (given) | Macro F1 (given) | Accuracy (unknown) |
|---|---|---|---|---|
| apple | 62 | 58.1 % | 55.7 % | 8.1 % |
| cherry | 15 | 46.7 % | 63.6 % | 6.7 % |
| corn | 112 | 27.7 % | 30.0 % | 24.1 % |
| grape | 313 | 45.7 % | 43.4 % | 4.2 % |
| peach | 15 | 46.7 % | 63.6 % | 0.0 % |
| pepper | 39 | 66.7 % | 65.2 % | 33.3 % |
| potato | 211 | 58.3 % | 51.4 % | 26.1 % |
| strawberry | 14 | 0.0 % | 0.0 % | 0.0 % |
| tomato | 211 | 35.1 % | 25.6 % | 23.7 % |

Most frequent errors per crop (crop given):

- **apple:** apple_healthy read as apple_apple_scab (6), apple_cedar_apple_rust read as apple_black_rot (5), apple_cedar_apple_rust read as apple_apple_scab (5)
- **cherry:** cherry_healthy read as cherry_powdery_mildew (8)
- **corn:** corn_northern_leaf_blight read as corn_cercospora_leaf_spot_gray_leaf_spot (33), corn_common_rust read as corn_cercospora_leaf_spot_gray_leaf_spot (17), corn_common_rust read as corn_healthy (8)
- **grape:** grape_healthy read as grape_leaf_blight_isariopsis_leaf_spot (53), grape_leaf_blight_isariopsis_leaf_spot read as grape_black_rot (31), grape_leaf_blight_isariopsis_leaf_spot read as grape_esca_black_measles (29)
- **peach:** peach_healthy read as peach_bacterial_spot (8)
- **pepper:** pepper_bacterial_spot read as pepper_healthy (12), pepper_healthy read as pepper_bacterial_spot (1)
- **potato:** potato_healthy read as potato_late_blight (47), potato_late_blight read as potato_early_blight (23), potato_early_blight read as potato_late_blight (15)
- **strawberry:** strawberry_healthy read as strawberry_leaf_scorch (14)
- **tomato:** tomato_septoria_leaf_spot read as tomato_early_blight (17), tomato_leaf_mold read as tomato_late_blight (15), tomato_bacterial_spot read as tomato_late_blight (13)

## Per source (crop given)

| Source | Photos | Accuracy | Macro F1 |
|---|---|---|---|
| gvlid | 286 | 45.8 % | 42.7 % |
| plantdoc | 561 | 41.0 % | 40.7 % |
| potato_field | 145 | 59.3 % | 54.6 % |

## Weakest classes (crop given)

| Class | Photos | F1 |
|---|---|---|
| tomato_spider_mites two-spotted_spider_mite | 1 | 0.0 % |
| strawberry_healthy | 14 | 0.0 % |
| tomato_bacterial_spot | 32 | 0.0 % |
| tomato_tomato_mosaic_virus | 16 | 9.1 % |
| grape_leaf_blight_isariopsis_leaf_spot | 69 | 12.1 % |
| tomato_leaf_mold | 26 | 18.2 % |
| tomato_healthy | 13 | 25.0 % |
| tomato_early_blight | 26 | 28.3 % |
