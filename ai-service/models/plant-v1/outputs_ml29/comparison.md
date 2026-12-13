# Backbone comparison (ML-29)

Field numbers are on field_test, crop given. Models are chosen on the validation column.
Time is one photo of 3024x4032 with preprocessing, one CPU thread, on the training Mac.
v0.3.1 had 12 base epochs, the new backbones 5.

| Model | Validation field F1 | Field accuracy | Field macro F1 | Lab macro F1 | Wrong crop detected | Size | Time | Memory |
|---|---|---|---|---|---|---|---|---|
| v0.3.1 | 79.2 % | 84.8 % | 78.2 % | 99.2 % | 98.8 % | 16 MB | 96 ms | 320 MB |
| mobilenet_v3_large-288 | 79.5 % | 82.7 % | 76.6 % | 99.1 % | 97.8 % | 16 MB | 160 ms | 332 MB |
| efficientnet_v2_s-224 | 80.5 % | 86.1 % | 79.5 % | 99.0 % | 99.6 % | 77 MB | 195 ms | 393 MB |
| efficientnet_v2_s-288 | 83.0 % | 87.2 % | 80.5 % | 99.3 % | 98.8 % | 77 MB | 243 ms | 406 MB |
| convnext_tiny-224 | 78.3 % | 85.4 % | 79.6 % | 98.9 % | 99.0 % | 106 MB | 150 ms | 444 MB |
| convnext_tiny-288 | 77.9 % | 86.4 % | 80.0 % | 99.1 % | 99.0 % | 106 MB | 186 ms | 459 MB |

## Accuracy per crop (lab / field, percent)

| Crop | v0.3.1 | mobilenet_v3_large-288 | efficientnet_v2_s-224 | efficientnet_v2_s-288 | convnext_tiny-224 | convnext_tiny-288 |
|---|---|---|---|---|---|---|
| apple | 99 / 89 | 100 / 87 | 99 / 90 | 99 / 91 | 99 / 91 | 99 / 93 |
| cherry | 100 / - | 100 / - | 100 / - | 100 / - | 100 / - | 100 / - |
| corn | 99 / 75 | 98 / 71 | 97 / 79 | 98 / 79 | 98 / 76 | 99 / 78 |
| grape | 100 / 97 | 100 / 96 | 100 / 98 | 100 / 99 | 100 / 96 | 100 / 98 |
| peach | 100 / - | 100 / - | 100 / - | 100 / - | 100 / - | 100 / - |
| pepper | 98 / 87 | 100 / 91 | 96 / 91 | 98 / 91 | 97 / 100 | 97 / 87 |
| potato | 100 / 92 | 100 / 91 | 100 / 93 | 100 / 94 | 100 / 92 | 100 / 89 |
| strawberry | 100 / 92 | 100 / 77 | 100 / 85 | 100 / 92 | 100 / 92 | 100 / 92 |
| tomato | 99 / 74 | 99 / 73 | 99 / 72 | 99 / 76 | 99 / 74 | 99 / 76 |
