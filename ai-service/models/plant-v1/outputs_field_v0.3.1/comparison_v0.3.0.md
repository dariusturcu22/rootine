# v0.3.1 compared with v0.3.0 and v0.2.0 on the field test photos

All on the same 1291 photos of `field_test_manifest.csv`, with the metadata each model is served with. Crop given unless said.

## Overall

| Measure | v0.2.0 | v0.3.0 (calibrated) | v0.3.1 |
|---|---|---|---|
| Accuracy | 41.4 % | 48.4 % | 84.5 % |
| Macro F1 | 30.7 % | 42.2 % | 77.8 % |
| Accuracy, crop unknown | 13.0 % | 22.8 % | 79.8 % |
| Macro F1, crop unknown | 8.9 % | 18.9 % | 66.2 % |
| Calibration error (lower is better) | 45.9 % | 3.7 % | 3.1 % |
| False wrong-crop alarms (lower is better) | 71.4 % | 13.9 % | 1.7 % |
| Wrong crop detected | 94.3 % | 90.9 % | 98.7 % |
| Answers marked confident | 89.6 % | 25.3 % | 87.6 % |
| Accuracy when confident | 43.0 % | 72.8 % | 90.6 % |

## Per crop

| Crop | Photos | Accuracy v0.3.0 | Accuracy v0.3.1 | Macro F1 v0.3.0 | Macro F1 v0.3.1 |
|---|---|---|---|---|---|
| apple | 298 | 46.6 % | 89.3 % | 34.3 % | 83.8 % |
| corn | 316 | 46.8 % | 73.7 % | 44.5 % | 74.0 % |
| grape | 223 | 51.1 % | 97.3 % | 57.2 % | 97.4 % |
| pepper | 23 | 78.3 % | 87.0 % | 77.6 % | 83.9 % |
| potato | 190 | 59.0 % | 92.1 % | 48.5 % | 84.2 % |
| strawberry | 13 | 30.8 % | 92.3 % | 29.1 % | 90.2 % |
| tomato | 228 | 39.5 % | 73.7 % | 31.4 % | 62.5 % |

## Limits

- The test photos come from the same sources as the training photos. Expect lower numbers on a new source.
- 12 of the 38 classes have no field photos.
