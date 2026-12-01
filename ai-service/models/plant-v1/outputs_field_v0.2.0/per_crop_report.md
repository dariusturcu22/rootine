# Field evaluation: v0.2.0

1076 field photos from `field_test_manifest.csv`, classified like POST /v1/predict (production preprocessing and classifier).

## Overall

| Mode | Accuracy | Macro F1 |
|---|---|---|
| Crop given | 38.8 % | 33.7 % |
| Crop unknown (38 classes compete) | 6.7 % | 7.3 % |

With no crop given, the right crop was found in 18.1 %.

## Crop check and confidence

- Right crop passed, `crop_check` said mismatch: 82.3 % (false alarms).
- Wrong crop passed, `crop_check` said mismatch: 90.9 % (detected).
- Status `confident` for 87.8 % of the photos. Accuracy when confident: 38.9 %.

## Per crop

| Crop | Photos | Accuracy (given) | Macro F1 (given) | Accuracy (unknown) |
|---|---|---|---|---|
| apple | 83 | 51.8 % | 52.8 % | 2.4 % |
| cherry | 18 | 44.4 % | 61.5 % | 0.0 % |
| corn | 112 | 28.6 % | 30.6 % | 20.5 % |
| grape | 321 | 45.2 % | 37.9 % | 0.6 % |
| peach | 33 | 60.6 % | 75.5 % | 0.0 % |
| pepper | 41 | 53.7 % | 45.3 % | 19.5 % |
| potato | 210 | 43.3 % | 43.9 % | 3.8 % |
| strawberry | 29 | 37.9 % | 55.0 % | 13.8 % |
| tomato | 229 | 19.7 % | 10.3 % | 10.9 % |

Most frequent errors per crop (crop given):

- **apple:** apple_apple_scab read as apple_healthy (7), apple_cedar_apple_rust read as apple_black_rot (7), apple_cedar_apple_rust read as apple_apple_scab (7)
- **cherry:** cherry_healthy read as cherry_powdery_mildew (10)
- **corn:** corn_northern_leaf_blight read as corn_cercospora_leaf_spot_gray_leaf_spot (21), corn_common_rust read as corn_cercospora_leaf_spot_gray_leaf_spot (14), corn_common_rust read as corn_healthy (11)
- **grape:** grape_leaf_blight_isariopsis_leaf_spot read as grape_esca_black_measles (41), grape_healthy read as grape_esca_black_measles (33), grape_black_rot read as grape_esca_black_measles (26)
- **peach:** peach_healthy read as peach_bacterial_spot (13)
- **pepper:** pepper_bacterial_spot read as pepper_healthy (19)
- **potato:** potato_late_blight read as potato_early_blight (65), potato_healthy read as potato_early_blight (30), potato_healthy read as potato_late_blight (12)
- **strawberry:** strawberry_healthy read as strawberry_leaf_scorch (18)
- **tomato:** tomato_bacterial_spot read as tomato_late_blight (19), tomato_septoria_leaf_spot read as tomato_late_blight (17), tomato_leaf_mold read as tomato_late_blight (17)

## Per source (crop given)

| Source | Photos | Accuracy | Macro F1 |
|---|---|---|---|
| gvlid | 279 | 43.4 % | 35.5 % |
| plantdoc | 650 | 37.7 % | 36.7 % |
| potato_field | 147 | 34.7 % | 48.5 % |

## Weakest classes (crop given)

| Class | Photos | F1 |
|---|---|---|
| tomato_spider_mites two-spotted_spider_mite | 1 | 0.0 % |
| tomato_healthy | 19 | 0.0 % |
| tomato_leaf_mold | 27 | 0.0 % |
| tomato_bacterial_spot | 33 | 0.0 % |
| tomato_tomato_mosaic_virus | 16 | 4.8 % |
| grape_leaf_blight_isariopsis_leaf_spot | 69 | 8.9 % |
| tomato_septoria_leaf_spot | 45 | 12.9 % |
| tomato_tomato_yellow_leaf_curl_virus | 24 | 17.1 % |
