"""Which backbones train.py and finetune.py can build, and on which device they train.

Every backbone comes from torchvision and has the same layout: `features` (the backbone) and
`classifier` (the head, whose last layer gives one score per class).
"""

import functools
from types import ModuleType

import torch
import torch.nn as nn
from torchvision import models

DEFAULT_ARCHITECTURE = "mobilenet_v3_large"
ARCHITECTURES = (DEFAULT_ARCHITECTURE, "efficientnet_v2_s", "convnext_tiny")
DEVICES = ("auto", "cpu", "cuda", "xpu", "mps")
# "timm:<model name>" takes any timm backbone, with its own pre-trained weights.
TIMM_PREFIX = "timm:"
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def allow_onnx_resize(timm: ModuleType) -> None:
    """Transformers resize their position table without antialiasing, which ONNX cannot export."""
    timm.models.vision_transformer.resample_abs_pos_embed = functools.partial(
        timm.layers.resample_abs_pos_embed, antialias=False
    )


class TimmClassifier(nn.Module):
    """A timm backbone with the same `features` and `classifier` layout as torchvision.

    The pipeline normalizes photos with the ImageNet statistics, so the model converts them to
    the statistics its weights expect. The exported ONNX file includes that conversion.
    """

    def __init__(self, name: str, num_classes: int, pretrained: bool) -> None:
        super().__init__()
        import timm  # only training needs it

        allow_onnx_resize(timm)
        # Vision transformers only take other photo sizes than their own when asked to.
        options = {"dynamic_img_size": True} if "vit_" in name else {}
        self.features = timm.create_model(name, pretrained=pretrained, num_classes=0, **options)
        config = self.features.pretrained_cfg
        mean = torch.tensor(config["mean"]).view(1, 3, 1, 1)
        std = torch.tensor(config["std"]).view(1, 3, 1, 1)
        self.register_buffer("scale", torch.tensor(IMAGENET_STD).view(1, 3, 1, 1) / std)
        self.register_buffer("shift", (torch.tensor(IMAGENET_MEAN).view(1, 3, 1, 1) - mean) / std)
        with torch.no_grad():
            size = config["input_size"][-1]
            width = self.features.eval()(torch.zeros(1, 3, size, size)).shape[1]
        self.features.train()
        self.classifier = nn.Sequential(nn.Dropout(0.2), nn.Linear(width, num_classes))

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(images * self.scale + self.shift))


def build_model(
    num_classes: int, architecture: str = DEFAULT_ARCHITECTURE, pretrained: bool = True
) -> nn.Module:
    """A torchvision or timm model with a new head. pretrained=False downloads nothing."""
    if architecture.startswith(TIMM_PREFIX):
        return TimmClassifier(architecture.removeprefix(TIMM_PREFIX), num_classes, pretrained)
    if architecture not in ARCHITECTURES:
        raise ValueError(f"unknown architecture {architecture!r}, use one of {ARCHITECTURES}")
    model = models.get_model(architecture, weights="DEFAULT" if pretrained else None)
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, num_classes)
    return model


def pick_device(requested: str) -> torch.device:
    """'auto' takes an NVIDIA GPU first, then an Intel one, then the Apple GPU, then the CPU."""
    if requested != "auto":
        return torch.device(requested)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.xpu.is_available():
        return torch.device("xpu")
    return torch.device("mps" if torch.backends.mps.is_available() else "cpu")
