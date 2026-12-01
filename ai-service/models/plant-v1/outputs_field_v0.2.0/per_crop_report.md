# Field evaluation: v0.2.0

992 field photos from `field_test_manifest.csv`, classified like POST /v1/predict (production preprocessing and classifier).

## Overall

| Mode | Accuracy | Macro F1 |
|---|---|---|
| Crop given | 36.1 % | 28.7 % |
| Crop unknown (38 classes compete) | 6.9 % | 7.3 % |

With no crop given, the right crop was found in 19.6 %.

## Crop check and confidence

- Right crop passed, `crop_check` said mismatch: 81.2 % (false alarms).
- Wrong crop passed, `crop_check` said mismatch: 91.5 % (detected).
- Calibration error (crop given): 48.5 %. Lower is better; 0 means the stated confidence matches how often the model is right.
- Status `confident` for 86.5 % of the photos. Accuracy when confident: 36.6 %.

## Per crop

| Crop | Photos | Accuracy (given) | Macro F1 (given) | Accuracy (unknown) |
|---|---|---|---|---|
| apple | 62 | 40.3 % | 39.0 % | 9.7 % |
| cherry | 15 | 20.0 % | 33.3 % | 0.0 % |
| corn | 112 | 26.8 % | 29.8 % | 19.6 % |
| grape | 313 | 41.5 % | 35.1 % | 0.6 % |
| peach | 15 | 46.7 % | 63.6 % | 0.0 % |
| pepper | 39 | 48.7 % | 36.7 % | 17.9 % |
| potato | 211 | 46.0 % | 46.1 % | 4.3 % |
| strawberry | 14 | 7.1 % | 13.3 % | 0.0 % |
| tomato | 211 | 21.8 % | 11.9 % | 10.4 % |

Most frequent errors per crop (crop given):

- **apple:** apple_cedar_apple_rust read as apple_black_rot (8), apple_cedar_apple_rust read as apple_healthy (7), apple_healthy read as apple_apple_scab (6)
- **cherry:** cherry_healthy read as cherry_powdery_mildew (12)
- **corn:** corn_northern_leaf_blight read as corn_cercospora_leaf_spot_gray_leaf_spot (23), corn_common_rust read as corn_cercospora_leaf_spot_gray_leaf_spot (14), corn_northern_leaf_blight read as corn_healthy (12)
- **grape:** grape_leaf_blight_isariopsis_leaf_spot read as grape_esca_black_measles (41), grape_healthy read as grape_esca_black_measles (40), grape_black_rot read as grape_esca_black_measles (27)
- **peach:** peach_healthy read as peach_bacterial_spot (8)
- **pepper:** pepper_bacterial_spot read as pepper_healthy (20)
- **potato:** potato_late_blight read as potato_early_blight (61), potato_healthy read as potato_early_blight (30), potato_healthy read as potato_late_blight (12)
- **strawberry:** strawberry_healthy read as strawberry_leaf_scorch (13)
- **tomato:** tomato_bacterial_spot read as tomato_late_blight (17), tomato_leaf_mold read as tomato_late_blight (17), tomato_septoria_leaf_spot read as tomato_early_blight (15)

## Per source (crop given)

| Source | Photos | Accuracy | Macro F1 |
|---|---|---|---|
| gvlid | 286 | 42.3 % | 35.1 % |
| plantdoc | 561 | 32.6 % | 30.0 % |
| potato_field | 145 | 37.2 % | 50.8 % |

## Weakest classes (crop given)

| Class | Photos | F1 |
|---|---|---|
| tomato_spider_mites two-spotted_spider_mite | 1 | 0.0 % |
| tomato_healthy | 13 | 0.0 % |
| tomato_bacterial_spot | 32 | 0.0 % |
| tomato_leaf_mold | 26 | 6.9 % |
| tomato_tomato_yellow_leaf_curl_virus | 21 | 7.7 % |
| grape_leaf_blight_isariopsis_leaf_spot | 69 | 9.0 % |
| pepper_bacterial_spot | 21 | 9.1 % |
| strawberry_healthy | 14 | 13.3 % |
