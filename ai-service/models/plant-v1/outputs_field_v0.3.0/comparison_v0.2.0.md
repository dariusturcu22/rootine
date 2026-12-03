# v0.2.0 vs v0.3.0 on the field test photos

Both models on the same 1291 photos of `field_test_manifest.csv`. Crop given unless said.

## Overall

| Measure | v0.2.0 | v0.3.0 | v0.3.0 calibrated |
|---|---|---|---|
| Accuracy | 41.4 % | 48.4 % | 48.4 % |
| Macro F1 | 30.7 % | 42.2 % | 42.2 % |
| Accuracy, crop unknown | 13.0 % | 22.8 % | 22.8 % |
| Macro F1, crop unknown | 8.9 % | 18.9 % | 18.9 % |
| Calibration error (lower is better) | 45.9 % | 34.7 % | 3.7 % |
| False wrong-crop alarms (lower is better) | 71.4 % | 56.7 % | 13.9 % |
| Wrong crop detected | 94.3 % | 98.1 % | 90.9 % |
| Answers marked confident | 89.6 % | 84.7 % | 25.3 % |
| Accuracy when confident | 43.0 % | 51.3 % | 72.8 % |

## Per crop

| Crop | Photos | Accuracy v0.2.0 | Accuracy v0.3.0 | Macro F1 v0.2.0 | Macro F1 v0.3.0 |
|---|---|---|---|---|---|
| apple | 298 | 46.6 % | 46.6 % | 36.0 % | 34.3 % |
| corn | 316 | 42.4 % | 46.8 % | 37.0 % | 44.5 % |
| grape | 223 | 51.6 % | 51.1 % | 47.7 % | 57.2 % |
| pepper | 23 | 39.1 % | 78.3 % | 36.1 % | 77.6 % |
| potato | 190 | 40.5 % | 59.0 % | 41.0 % | 48.5 % |
| strawberry | 13 | 23.1 % | 30.8 % | 18.8 % | 29.1 % |
| tomato | 228 | 25.4 % | 39.5 % | 16.3 % | 31.4 % |
