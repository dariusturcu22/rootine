import io

import pytest
from PIL import Image

from training.benchmark import latency_summary, synthetic_photo

SECONDS = [0.010, 0.020, 0.030]
MIDDLE_MS = 20.0
SLOWEST_MS = 30.0
PHOTO_SIZE = (40, 30)


def test_latency_summary_is_in_milliseconds():
    summary = latency_summary(SECONDS)

    assert summary["p50_ms"] == pytest.approx(MIDDLE_MS)
    assert summary["max_ms"] == pytest.approx(SLOWEST_MS)
    assert MIDDLE_MS < summary["p95_ms"] <= SLOWEST_MS


def test_synthetic_photo_has_the_asked_size_and_is_repeatable():
    photo = synthetic_photo(*PHOTO_SIZE)

    assert Image.open(io.BytesIO(photo)).size == PHOTO_SIZE
    assert photo == synthetic_photo(*PHOTO_SIZE)
