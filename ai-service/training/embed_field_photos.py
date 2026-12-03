"""Embed every candidate field photo with CLIP, so the data can be cleaned (clean_field_data.py).

CLIP is a different model from ours, so its opinion about a photo is independent of the model we
want to measure. For every photo this stores:
  - a 512 number embedding (used to find near-duplicates and wrong labels),
  - the CLIP probability of each text description in SCENE_PROMPTS (used to find photos that are
    not a leaf: fruit, drawings, collages with text).

Needs torch and transformers (the Colab image has both; locally: pip install transformers).
Run from the ai-service folder, after the fetch_* scripts:
    python training/embed_field_photos.py
Output: training/datasets/field_embeddings.npz (not in Git).
"""

import logging
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from transformers import AutoImageProcessor, AutoModel, CLIPModel, CLIPProcessor

TRAINING_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TRAINING_DIR))
from prepare_field_testset import DATASETS, list_source_images, load_class_map  # noqa: E402

MODEL_NAME = "openai/clip-vit-base-patch32"
EMBEDDINGS = DATASETS / "field_embeddings.npz"
DINO_MODEL_NAME = "facebook/dinov2-base"
DINO_EMBEDDINGS = DATASETS / "field_embeddings_dino.npz"
BATCH_SIZE = 64
SCENE_PROMPTS = [
    "a close-up photo of a plant leaf",
    "a photo of leaves on a plant outdoors",
    "a photo of a whole plant growing in a garden or field",
    "a photo of fruit",
    "a drawing or illustration",
    "a collage of several pictures",
    "a slide or poster with text",
    "a photo of an insect",
    "a photo of soil or the ground",
    "a photo of flowers",
]
LEAF_PROMPT_COUNT = 3

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("embed_field_photos")


def load_rgb(path: Path) -> Image.Image:
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def embed_dino(paths: list[str]) -> None:
    """DINOv2 sees fine detail (lesion shape, texture) better than CLIP: used to judge labels."""
    model = AutoModel.from_pretrained(DINO_MODEL_NAME).eval()
    processor = AutoImageProcessor.from_pretrained(DINO_MODEL_NAME)
    features = []
    with torch.no_grad():
        for start in range(0, len(paths), BATCH_SIZE):
            images = [load_rgb(DATASETS / path) for path in paths[start : start + BATCH_SIZE]]
            hidden = model(**processor(images=images, return_tensors="pt")).last_hidden_state
            both = torch.cat([hidden[:, 0], hidden[:, 1:].mean(dim=1)], dim=-1)
            features.append(torch.nn.functional.normalize(both, dim=-1).numpy())
            if (start // BATCH_SIZE) % 10 == 0:
                log.info("dino %d / %d", start, len(paths))
    np.savez(DINO_EMBEDDINGS, paths=np.array(paths), embeddings=np.concatenate(features))
    log.info("saved %s", DINO_EMBEDDINGS)


def main() -> None:
    paths = list_source_images(load_class_map())["path"].tolist()
    log.info("photos to embed: %d", len(paths))
    if "--dino" in sys.argv:
        embed_dino(paths)
        return
    model = CLIPModel.from_pretrained(MODEL_NAME).eval()
    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    with torch.no_grad():
        text = processor(text=SCENE_PROMPTS, return_tensors="pt", padding=True)
        text_features = model.text_projection(model.text_model(**text).pooler_output)
        text_features = torch.nn.functional.normalize(text_features, dim=-1)
        embeddings, scene_probabilities = [], []
        for start in range(0, len(paths), BATCH_SIZE):
            images = [load_rgb(DATASETS / path) for path in paths[start : start + BATCH_SIZE]]
            pixels = processor(images=images, return_tensors="pt")
            projected = model.visual_projection(model.vision_model(**pixels).pooler_output)
            features = torch.nn.functional.normalize(projected, dim=-1)
            logits = model.logit_scale.exp() * features @ text_features.T
            embeddings.append(features.numpy())
            scene_probabilities.append(logits.softmax(dim=-1).numpy())
            if (start // BATCH_SIZE) % 10 == 0:
                log.info("%d / %d", start, len(paths))
    np.savez(
        EMBEDDINGS,
        paths=np.array(paths),
        embeddings=np.concatenate(embeddings).astype(np.float32),
        scene_probabilities=np.concatenate(scene_probabilities).astype(np.float32),
        prompts=np.array(SCENE_PROMPTS),
    )
    log.info("saved %s", EMBEDDINGS)


if __name__ == "__main__":
    main()
