# Which model should Rootine use? (ML-29)

Rootine recognises the disease on a leaf photo. This page records every model we trained to
improve it, how we compared them and what we gave up with each choice.

## In short

![Accuracy by release](figures/history.png)

The largest step came from training on photos taken in the field, not from a bigger model:

| Release | What changed | Field accuracy |
|---|---|---|
| v0.2.0 | 38 classes, laboratory photos only | 41.4 % |
| v0.3.0 | Leaves placed on soil, sky and foliage backgrounds during training | 48.4 % |
| v0.3.1 | Fine-tuned on field photos, then calibrated | 84.5 % |
| ML-29 | Newer backbones, stronger pre-trained weights, larger photos | see below |

The release reports give 84.5 % for v0.3.1. Run again on 13 December with the current test code
it gives 84.8 %, which is the number used in the table below.

## How we compare

- **Training photos:** PlantVillage (laboratory, 38 classes) and 2,884 field photos.
- **Choosing:** the model with the best macro F1 on the validation field photos (fold 0 of the
  field training set).
- **Testing:** 1,291 field photos that no model trained on and that never choose a model. A
  sample of 2,000 laboratory photos checks that the laboratory score is not lost.
- **Cost:** size of the ONNX file, time to classify one 12 MP photo on one CPU thread of an
  Apple M5, and peak memory.

## Results

<!-- results-table:start -->
| Model | Machine | Validation F1 | Field accuracy | Field macro F1 | Crop unknown | Lab accuracy | Size | Time, 1 thread | Memory |
|---|---|---|---|---|---|---|---|---|---|
| ConvNeXt-Small 384 · 22k · r2 | Colab | 86.2% | 89.8% | 82.3% | 87.4% | 98.8% | 189 MB | 269 ms | 591 MB |
| EfficientNetV2-S 384 · 1k · r2 | Mac | 85.2% | 89.2% | 82.5% | 86.1% | 99.0% | 77 MB | 132 ms | 421 MB |
| ConvNeXt-Tiny 384 · 22k · r2 | Kaggle | 86.9% | 89.1% | 82.0% | 87.6% | 99.1% | 106 MB | 195 ms | 506 MB |
| DINOv2 ViT-B 392 · PlantCLEF · r2 | Kaggle | 85.8% | 88.5% | 84.0% | 87.8% | 98.8% | 331 MB | 334 ms | 823 MB |
| EfficientNetV2-M 384 · 21k · r2 | Kaggle | 84.1% | 88.1% | 81.9% | 85.1% | 99.2% | 202 MB | 165 ms | 549 MB |
| EfficientNetV2-S 288 · 1k · r1 | Mac | 83.0% | 87.2% | 80.5% | 83.0% | 99.4% | 77 MB | 106 ms | 405 MB |
| EfficientNetV2-S 384 · 21k · r2 | Mac | 84.0% | 86.6% | 78.4% | 82.8% | 98.7% | 77 MB | 132 ms | 417 MB |
| ConvNeXt-Tiny 288 · 1k · r1 | Mac | 77.9% | 86.4% | 80.0% | 82.2% | 99.2% | 106 MB | 143 ms | 459 MB |
| EfficientNetV2-S 224 · 1k · r1 | Mac | 80.5% | 86.1% | 79.5% | 82.2% | 99.2% | 77 MB | 93 ms | 391 MB |
| MobileNetV3-Large 384 · 21k · r2 | Mac | 82.0% | 85.9% | 79.3% | 80.5% | 98.7% | 16 MB | 92 ms | 348 MB |
| ConvNeXt-Tiny 224 · 1k · r1 | Mac | 78.3% | 85.4% | 79.6% | 81.0% | 99.0% | 106 MB | 116 ms | 444 MB |
| EfficientNetV2-S 288 · 21k · r2 | Mac | 81.4% | 85.1% | 78.1% | 81.2% | 98.7% | 77 MB | 106 ms | 407 MB |
| v0.3.1 in production | Mac | 79.2% | 84.8% | 78.2% | 80.2% | 99.3% | 16 MB | 77 ms | 312 MB |
| MobileNetV3-Large 288 · 1k · r1 | Mac | 79.5% | 82.7% | 76.6% | 78.4% | 99.2% | 16 MB | 82 ms | 325 MB |
<!-- results-table:end -->

![Accuracy and macro F1 of every model](figures/accuracy.png)

## Proposed choice: ConvNeXt-Tiny 384

It has the best validation score (86.9 %). Compared with the model in production, on the field
test photos:

| | v0.3.1 | ConvNeXt-Tiny 384 |
|---|---|---|
| Accuracy, crop given | 84.8 % | 89.1 % |
| Macro F1 | 78.2 % | 82.0 % |
| Size | 16 MB | 106 MB |
| Time per photo, one thread | 77 ms | 195 ms |

The top five models are close (validation 84.1 % to 86.9 %), closer than one training run can
separate. So the choice between them is mostly about cost.

## Next: retrain three models on the full dataset (ML-30)

| Model | Why it stays |
|---|---|
| ConvNeXt-Tiny 384 | Best validation score |
| EfficientNetV2-S 384 (1k) | Smallest and fastest of the top group |
| DINOv2 ViT-B 392 | Best test macro F1, from a plant-specific starting point |

ConvNeXt-Small 384 is left out: it is the same family as ConvNeXt-Tiny and costs more. The
model we ship is then chosen again on the validation photos.

## What we gave up with each choice

| Option | What we get | What we give up |
|---|---|---|
| ConvNeXt-Tiny 384 | Best validation score | 6.6 times the size of v0.3.1 and 2.5 times its time |
| EfficientNetV2-S 384 (1k) | Smallest and fastest of the top group (77 MB, 132 ms) | 1.7 points of validation score |
| ConvNeXt-Small 384 | Best test accuracy (89.8 %) | 189 MB and 269 ms |
| DINOv2 ViT-B 392 | Best test macro F1 (84.0 %), so it is the most even across diseases | 331 MB, 334 ms and 823 MB of memory |
| MobileNetV3-Large 384 | Same 16 MB file as today, 92 ms | Only 1.1 points of accuracy more than v0.3.1 |

INT8 quantization, planned for the final model, should make every file smaller. Its effect on
accuracy and time still has to be measured.

![Accuracy against time per photo](figures/tradeoff.png)

![Accuracy per crop](figures/per-crop.png)

Accuracy per crop in percent, laboratory / field. Cherry and peach have no field photos.

<!-- crop-table:start -->
| Model | apple | cherry | corn | grape | peach | pepper | potato | strawberry | tomato |
|---|---|---|---|---|---|---|---|---|---|
| ConvNeXt-Small 384 · 22k · r2 | 100 / 95 | 100 / - | 99 / 84 | 100 / 99 | 100 / - | 90 / 96 | 100 / 93 | 100 / 100 | 99 / 78 |
| EfficientNetV2-S 384 · 1k · r2 | 99 / 94 | 100 / - | 97 / 81 | 100 / 100 | 100 / - | 96 / 96 | 100 / 94 | 100 / 92 | 99 / 79 |
| ConvNeXt-Tiny 384 · 22k · r2 | 100 / 94 | 100 / - | 99 / 84 | 99 / 99 | 99 / - | 98 / 96 | 100 / 93 | 100 / 92 | 99 / 76 |
| DINOv2 ViT-B 392 · PlantCLEF · r2 | 99 / 94 | 100 / - | 98 / 78 | 100 / 100 | 99 / - | 94 / 91 | 100 / 97 | 100 / 100 | 99 / 79 |
| EfficientNetV2-M 384 · 21k · r2 | 99 / 90 | 100 / - | 99 / 81 | 100 / 99 | 100 / - | 96 / 96 | 100 / 96 | 100 / 85 | 99 / 78 |
| EfficientNetV2-S 288 · 1k · r1 | 99 / 91 | 100 / - | 98 / 79 | 100 / 99 | 100 / - | 98 / 91 | 100 / 94 | 100 / 92 | 99 / 76 |
| EfficientNetV2-S 384 · 21k · r2 | 99 / 92 | 100 / - | 98 / 80 | 100 / 96 | 100 / - | 98 / 100 | 99 / 95 | 100 / 92 | 98 / 71 |
| ConvNeXt-Tiny 288 · 1k · r1 | 99 / 93 | 100 / - | 99 / 78 | 100 / 98 | 100 / - | 97 / 87 | 100 / 89 | 100 / 92 | 99 / 76 |
| EfficientNetV2-S 224 · 1k · r1 | 99 / 90 | 100 / - | 97 / 79 | 100 / 98 | 100 / - | 96 / 91 | 100 / 93 | 100 / 85 | 99 / 72 |
| MobileNetV3-Large 384 · 21k · r2 | 99 / 91 | 95 / - | 99 / 78 | 99 / 96 | 100 / - | 96 / 96 | 100 / 93 | 100 / 62 | 99 / 75 |
| ConvNeXt-Tiny 224 · 1k · r1 | 99 / 91 | 100 / - | 98 / 76 | 100 / 96 | 100 / - | 97 / 100 | 100 / 92 | 100 / 92 | 99 / 74 |
| EfficientNetV2-S 288 · 21k · r2 | 99 / 88 | 100 / - | 97 / 77 | 100 / 97 | 100 / - | 96 / 96 | 100 / 94 | 100 / 100 | 98 / 71 |
| v0.3.1 in production | 99 / 89 | 100 / - | 99 / 75 | 100 / 97 | 100 / - | 98 / 87 | 100 / 92 | 100 / 92 | 99 / 74 |
| MobileNetV3-Large 288 · 1k · r1 | 100 / 87 | 100 / - | 98 / 71 | 100 / 96 | 100 / - | 100 / 91 | 100 / 91 | 100 / 77 | 99 / 73 |
<!-- crop-table:end -->

## What we tried

### Before ML-29 (v0.3.1)

Five fine-tuning settings, screened on the same validation fold
([experiments](../../ai-service/models/plant-v1/outputs_38c_finetuned/experiments.md)):

| Setting | Validation field macro F1 |
|---|---|
| Default | 77.0 % |
| Half of each batch from field photos | 77.0 % |
| Higher learning rate (kept) | 79.2 % |
| Lower learning rate | 77.7 % |
| No random zoom | 78.3 % |

### Round 1: newer backbones

EfficientNetV2-S and ConvNeXt-Tiny with ImageNet-1k weights, at 224 and 288 pixels, on a Mac.
Five base epochs and at most eight fine-tuning epochs. Four of the five runs reached the limit
of eight, so this round did not settle the question.

### Round 2: equal budget, stronger weights, larger photos

Up to 6 base epochs at 224 and up to 16 fine-tuning epochs at the model's own size, stopping
after 4 epochs without improvement. ConvNeXt and DINOv2 use smaller learning rates. Runs were
also limited by time, on a Mac, Google Colab and Kaggle (NVIDIA T4).

New in this round:

- ImageNet-21k and 22k weights instead of 1k.
- Photos of 384 pixels instead of 224 to 288.
- A transformer pre-trained on plant photos (DINOv2, PlantCLEF 2024, CC BY 4.0).

### What we learned

- **Larger photos helped.** EfficientNetV2-S with the same ImageNet-1k weights scored 86.1 % at
  224 pixels, 87.2 % at 288 and 89.2 % at 384. The 384 run also had more epochs.
- **ImageNet-21k weights did not help EfficientNetV2-S.** At 384 pixels they scored 86.6 %
  against 89.2 % for 1k. The 21k run stopped early, after 8 epochs, against 12.
- **A plant-specific starting point is strong but expensive.** DINOv2 reached its best epoch
  after 3 epochs and has the best macro F1.
- **The laboratory score stayed** between 98.7 % and 99.4 % for every model.
- **Tomato stays the hardest crop**, with less than 80 % on field photos for every top model.

## Limits

- The new field test set planned in ML-27 does not exist yet. These numbers are on the current
  field test photos and should be run again on that set.
- All models stay under the ticket's limit of 1 second per photo, measured on an Apple M5. The
  server is slower, so the chosen model has to be timed there.

- Each model was trained once. Differences of about one point are within the noise of one run.
- The runs did not all get the same number of epochs, because of the time limits.
- The test photos come from the same sources as the field training photos. A new source will
  give lower scores.
- 12 of the 38 classes have no field photos.

## Reproduce

Training scripts are in `ai-service/training`. Model files are not in Git. The commands are in
the [AI section of SETUP.md](../../SETUP.md#ai-service).
