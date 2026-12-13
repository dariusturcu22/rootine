"""Measure what a model costs to serve: file size, CPU latency and memory (ML-29).

The photo goes through the same preprocessing and ONNX Runtime session as the service. It is
random noise the size of a phone photo, so decoding is not faster than in real use. Run each
model in its own process, so that the memory peak is its own.

Run from the ai-service folder:
    python training/benchmark.py --model-file models/plant-v1/model.onnx --input-size 224
"""

import argparse
import io
import json
import logging
import resource
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE_DIR))
from app.inference.classifier import create_inference_session  # noqa: E402
from app.inference.preprocess import preprocess_image  # noqa: E402

MODEL_DIR = AI_SERVICE_DIR / "models" / "plant-v1"
PHONE_PHOTO = (3024, 4032)
BYTES_PER_MB = 1024 * 1024
MS_PER_SECOND = 1000
P95 = 95
SEED = 42

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("benchmark")


def synthetic_photo(width: int, height: int) -> bytes:
    """A JPEG of random noise, always the same for one size."""
    pixels = np.random.default_rng(SEED).integers(0, 256, (height, width, 3), dtype=np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


def latency_summary(seconds: list[float]) -> dict[str, float]:
    milliseconds = np.asarray(seconds) * MS_PER_SECOND
    return {
        "p50_ms": round(float(np.median(milliseconds)), 1),
        "p95_ms": round(float(np.percentile(milliseconds, P95)), 1),
        "max_ms": round(float(milliseconds.max()), 1),
    }


def peak_memory_mb() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    bytes_used = peak if sys.platform == "darwin" else peak * 1024
    return round(bytes_used / BYTES_PER_MB, 1)


def open_session(model_file: Path, threads: int) -> ort.InferenceSession:
    """threads=0 is the service's own setting. A number imitates a smaller server."""
    if not threads:
        return create_inference_session(model_file)
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    return ort.InferenceSession(str(model_file), options, providers=["CPUExecutionProvider"])


def measure(args: argparse.Namespace) -> dict[str, object]:
    photo = args.photo.read_bytes() if args.photo else synthetic_photo(*PHONE_PHOTO)
    mean, std = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
    session = open_session(args.model_file, args.threads)
    input_name = session.get_inputs()[0].name
    inference, total = [], []
    for run in range(args.warmup + args.runs):
        started = time.perf_counter()
        tensor = preprocess_image(photo, args.input_size, mean, std)
        prepared = time.perf_counter()
        session.run(None, {input_name: tensor})
        finished = time.perf_counter()
        if run >= args.warmup:
            inference.append(finished - prepared)
            total.append(finished - started)
    return {
        "model_file": args.model_file.name,
        "input_size": args.input_size,
        "threads": args.threads or "default",
        "runs": args.runs,
        "model_mb": round(args.model_file.stat().st_size / BYTES_PER_MB, 1),
        "inference": latency_summary(inference),
        "with_preprocessing": latency_summary(total),
        "peak_memory_mb": peak_memory_mb(),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--model-file", type=Path, default=MODEL_DIR / "model.onnx")
    parser.add_argument("--input-size", type=int, default=224)
    parser.add_argument("--photo", type=Path, default=None, help="a real photo instead of noise")
    parser.add_argument("--threads", type=int, default=0, help="0 = as the service")
    parser.add_argument("--runs", type=int, default=100)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    result = json.dumps(measure(args), indent=2)
    log.info(result)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
