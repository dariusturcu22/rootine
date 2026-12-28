# Lab vs. Field evaluation: v0.3.1

Unified benchmark comparing **Lab (PlantVillage test split)** against **Field (new unseen field sources)** through the production `POST /v1/predict` pipeline.

## Summary: Lab vs. Field

| Metric | Lab (PlantVillage) | Field (New set) |
|---|---|---|
| Support (photos) | 6170 | 1519 |
| Accuracy (crop given) | 99.4 % | 43.2 % |
| Macro F1 (crop given) | 99.3 % | 40.6 % |
| Accuracy (crop unknown) | 99.3 % | 26.7 % |
| Macro F1 (crop unknown) | 99.1 % | 22.9 % |
| Crop accuracy (unknown) | 99.9 % | 64.1 % |
| Crop-check mismatch rate (false alarm) | 0.1 % | 23.0 % |
| Wrong-crop detection rate | 100.0 % | 89.9 % |
| Calibration error (ECE) | 0.3 % | 27.4 % |

## Per-crop comparison (crop given)

| Crop | Lab Support | Lab Acc | Lab F1 | Field Support | Field Acc | Field F1 | Acc Gap (Field - Lab) |
|---|---|---|---|---|---|---|---|
| apple | 471 | 99.8 % | 99.8 % | 148 | 51.3 % | 53.2 % | -48.4 pp |
| cherry | 258 | 100.0 % | 100.0 % | 102 | 56.9 % | 56.6 % | -43.1 pp |
| corn | 572 | 98.4 % | 97.7 % | 129 | 27.9 % | 28.0 % | -70.5 pp |
| grape | 595 | 100.0 % | 100.0 % | 106 | 55.7 % | 54.5 % | -44.3 pp |
| peach | 499 | 100.0 % | 100.0 % | 74 | 33.8 % | 32.3 % | -66.2 pp |
| pepper | 427 | 98.1 % | 97.8 % | 49 | 95.9 % | 73.9 % | -2.2 pp |
| potato | 324 | 100.0 % | 100.0 % | 122 | 41.0 % | 34.7 % | -59.0 pp |
| strawberry | 284 | 100.0 % | 100.0 % | 83 | 79.5 % | 73.3 % | -20.5 pp |
| tomato | 2740 | 99.3 % | 99.0 % | 706 | 34.0 % | 24.5 % | -65.3 pp |

## Lab (PlantVillage)

6170 photos from `splits_all_38c.csv (split=test)`, classified like POST /v1/predict (production preprocessing and classifier).

### Overall

| Mode | Accuracy | Macro F1 |
|---|---|---|
| Crop given | 99.4 % | 99.3 % |
| Crop unknown (38 classes compete) | 99.3 % | 99.1 % |

With no crop given, the right crop was found in 99.9 %.

### Crop check and confidence

- Right crop passed, `crop_check` said mismatch: 0.1 % (false alarms).
- Wrong crop passed, `crop_check` said mismatch: 100.0 % (detected).
- Calibration error (crop given): 0.3 %. Lower is better; 0 means the stated confidence matches how often the model is right.
- Status `confident` for 99.6 % of the photos. Accuracy when confident: 99.5 %.

### Per crop

| Crop | Support | Accuracy (given) | Macro F1 (given) | Crop-check mismatch | Accuracy (unknown) |
|---|---|---|---|---|---|
| apple | 471 | 99.8 % | 99.8 % | 0.0 % | 99.8 % |
| cherry | 258 | 100.0 % | 100.0 % | 0.0 % | 100.0 % |
| corn | 572 | 98.4 % | 97.7 % | 0.0 % | 98.4 % |
| grape | 595 | 100.0 % | 100.0 % | 0.0 % | 100.0 % |
| peach | 499 | 100.0 % | 100.0 % | 0.0 % | 99.8 % |
| pepper | 427 | 98.1 % | 97.8 % | 0.9 % | 97.0 % |
| potato | 324 | 100.0 % | 100.0 % | 0.0 % | 100.0 % |
| strawberry | 284 | 100.0 % | 100.0 % | 0.0 % | 100.0 % |
| tomato | 2740 | 99.3 % | 99.0 % | 0.0 % | 99.3 % |

Most frequent errors per crop (crop given):

- **apple:** apple_apple_scab read as apple_healthy (1)
- **cherry:** no errors
- **corn:** corn_northern_leaf_blight read as corn_cercospora_leaf_spot_gray_leaf_spot (8), corn_cercospora_leaf_spot_gray_leaf_spot read as corn_northern_leaf_blight (1)
- **grape:** no errors
- **peach:** no errors
- **pepper:** pepper_healthy read as pepper_bacterial_spot (8)
- **potato:** no errors
- **strawberry:** no errors
- **tomato:** tomato_septoria_leaf_spot read as tomato_early_blight (4), tomato_target_spot read as tomato_spider_mites two-spotted_spider_mite (3), tomato_early_blight read as tomato_late_blight (2)

### Weakest classes (crop given)

| Class | Support | F1 |
|---|---|---|
| corn_cercospora_leaf_spot_gray_leaf_spot | 72 | 94.0 % |
| corn_northern_leaf_blight | 143 | 96.8 % |
| pepper_bacterial_spot | 124 | 96.9 % |
| tomato_early_blight | 136 | 97.1 % |
| tomato_tomato_mosaic_virus | 48 | 98.0 % |
| pepper_healthy | 303 | 98.7 % |
| tomato_target_spot | 213 | 98.8 % |
| tomato_spider_mites two-spotted_spider_mite | 296 | 98.8 % |

## Field (New benchmark)

1519 photos from `field_benchmark_manifest.csv`, classified like POST /v1/predict (production preprocessing and classifier).

### Overall

| Mode | Accuracy | Macro F1 |
|---|---|---|
| Crop given | 43.2 % | 40.6 % |
| Crop unknown (38 classes compete) | 26.7 % | 22.9 % |

With no crop given, the right crop was found in 64.1 %.

### Crop check and confidence

- Right crop passed, `crop_check` said mismatch: 23.0 % (false alarms).
- Wrong crop passed, `crop_check` said mismatch: 89.9 % (detected).
- Calibration error (crop given): 27.4 %. Lower is better; 0 means the stated confidence matches how often the model is right.
- Status `confident` for 65.9 % of the photos. Accuracy when confident: 50.5 %.

### Per crop

| Crop | Support | Accuracy (given) | Macro F1 (given) | Crop-check mismatch | Accuracy (unknown) |
|---|---|---|---|---|---|
| apple | 148 | 51.3 % | 53.2 % | 31.1 % | 30.4 % |
| cherry | 102 | 56.9 % | 56.6 % | 91.2 % | 2.0 % |
| corn | 129 | 27.9 % | 28.0 % | 0.8 % | 27.1 % |
| grape | 106 | 55.7 % | 54.5 % | 5.7 % | 30.2 % |
| peach | 74 | 33.8 % | 32.3 % | 96.0 % | 4.0 % |
| pepper | 49 | 95.9 % | 73.9 % | 4.1 % | 87.8 % |
| potato | 122 | 41.0 % | 34.7 % | 65.6 % | 9.0 % |
| strawberry | 83 | 79.5 % | 73.3 % | 24.1 % | 55.4 % |
| tomato | 706 | 34.0 % | 24.5 % | 4.4 % | 26.8 % |

Most frequent errors per crop (crop given):

- **apple:** apple_cedar_apple_rust read as apple_apple_scab (28), apple_apple_scab read as apple_cedar_apple_rust (21), apple_healthy read as apple_apple_scab (8)
- **cherry:** cherry_healthy read as cherry_powdery_mildew (30), cherry_powdery_mildew read as cherry_healthy (14)
- **corn:** corn_cercospora_leaf_spot_gray_leaf_spot read as corn_northern_leaf_blight (29), corn_cercospora_leaf_spot_gray_leaf_spot read as corn_common_rust (18), corn_healthy read as corn_northern_leaf_blight (15)
- **grape:** grape_healthy read as grape_black_rot (39), grape_black_rot read as grape_healthy (7), grape_black_rot read as grape_esca_black_measles (1)
- **peach:** peach_healthy read as peach_bacterial_spot (49)
- **pepper:** pepper_bacterial_spot read as pepper_healthy (2)
- **potato:** potato_healthy read as potato_late_blight (33), potato_healthy read as potato_early_blight (24), potato_late_blight read as potato_early_blight (10)
- **strawberry:** strawberry_leaf_scorch read as strawberry_healthy (11), strawberry_healthy read as strawberry_leaf_scorch (6)
- **tomato:** tomato_spider_mites two-spotted_spider_mite read as tomato_leaf_mold (45), tomato_leaf_mold read as tomato_early_blight (40), tomato_tomato_yellow_leaf_curl_virus read as tomato_healthy (26)

### Per source (crop given)

| Source | Support | Accuracy | Macro F1 |
|---|---|---|---|
| bugwood | 24 | 83.3 % | 54.2 % |
| corn_hf | 6 | 66.7 % | 73.3 % |
| inaturalist | 382 | 45.6 % | 55.5 % |
| mendeley_tomato | 259 | 30.5 % | 19.7 % |
| pepper_mendeley | 46 | 100.0 % | 100.0 % |
| plantcity | 706 | 37.0 % | 38.5 % |
| potato_bari | 23 | 87.0 % | 77.2 % |
| strawberry_mendeley | 59 | 89.8 % | 94.6 % |
| tomato_sylhet | 14 | 0.0 % | 0.0 % |

### Weakest classes (crop given)

| Class | Support | F1 |
|---|---|---|
| tomato_target_spot | 18 | 0.0 % |
| tomato_spider_mites two-spotted_spider_mite | 63 | 0.0 % |
| tomato_bacterial_spot | 89 | 9.5 % |
| tomato_tomato_yellow_leaf_curl_virus | 61 | 11.0 % |
| corn_cercospora_leaf_spot_gray_leaf_spot | 52 | 11.3 % |
| corn_northern_leaf_blight | 7 | 17.5 % |
| potato_healthy | 64 | 19.4 % |
| peach_healthy | 56 | 22.2 % |
