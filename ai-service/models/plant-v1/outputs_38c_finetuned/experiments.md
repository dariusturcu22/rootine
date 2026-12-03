# Fine-tuning experiments

- Final model: **lrhigh-f0**, calibrated, in `final-model/`.
- Best on the screening fold: **lrhigh**.
- Chosen on fold 0 only (time limit).

## Validation (field_train, used to choose)

| Run | Validated on | Best epoch | Field macro F1 | Lab macro F1 |
|---|---|---|---|---|
| default-f0 | fold 0 | 6 | 77.0 % | 99.4 % |
| field50-f0 | fold 0 | 4 | 77.0 % | 98.5 % |
| lrhigh-f0 | fold 0 | 7 | 79.2 % | 99.0 % |
| lrlow-f0 | fold 0 | 4 | 77.7 % | 98.3 % |
| nozoom-f0 | fold 0 | 8 | 78.3 % | 99.2 % |

## Test photos (field_test, never used to choose; crop given unless said)

Rows ending in `-only-<source>` hold only that source's test photos, from a model that never trained on that source.

| Model | Photos | Accuracy | Macro F1 | Macro F1, crop unknown | Calibration error | False wrong-crop alarms | Wrong crop detected |
|---|---|---|---|---|---|---|---|
| baseline-v0.3.0 | 1291 | 48.4 % | 42.2 % | 18.9 % | 35.1 % | 55.9 % | 98.1 % |
| lrhigh-f0-calibrated | 1291 | 84.7 % | 78.1 % | 67.8 % | 2.8 % | 1.9 % | 98.8 % |
