"""Run every fine-tuning experiment, evaluate it and keep all results (ML-19, ML-22).

Stages, in order:
  baselines  the released models on field_test
  screen     every setting, validated on fold 0
  confirm    the best challenger and the defaults again, on folds 1 and 2
  holdout    the chosen setting, validated on a source it never trains on
  final      calibrate the chosen fold 0 model and measure it again
  summary    one report of everything

Settings are chosen on field_train validation scores only, never on field_test.

Every output goes under --results. A step whose metrics file already exists there is skipped,
so after a disconnect the same command continues where it stopped.

Run from the ai-service folder:
    python training/run_experiments.py --results out --init-weights best.pt \
        --baseline v0.2.0=v020.onnx --baseline v0.3.0=v030.onnx
"""

import argparse
import hashlib
import json
import logging
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from statistics import mean
from typing import Any

TRAINING_DIR = Path(__file__).resolve().parent
AI_SERVICE_DIR = TRAINING_DIR.parent
DATASETS = TRAINING_DIR / "datasets"

DEFAULT = "default"
SETTINGS: dict[str, list[str]] = {
    DEFAULT: [],
    "nozoom": ["--min-zoom-scale", "1.0"],
    "field50": ["--field-fraction", "0.5"],
    "lrlow": ["--backbone-lr", "3e-5"],
    "lrhigh": ["--backbone-lr", "3e-4"],
}
SCREEN_FOLD = 0
CONFIRM_FOLDS = (1, 2)
HOLDOUT_SOURCES = ("gvlid", "plantdoc")
STAGES = ("baselines", "screen", "confirm", "holdout", "final", "summary")
TIMED = "timed"
TIMED_ORDER = (DEFAULT, "lrlow", "field50", "nozoom", "lrhigh")
FINISHING_MINUTES = 25
SHORTEST_RUN_MINUTES = 35
FINGERPRINT_LENGTH = 8
SECONDS_PER_MINUTE = 60
PERCENT = 100.0

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("run_experiments")


def fold_run(setting: str, fold: int) -> str:
    return f"{setting}-f{fold}"


def holdout_run(setting: str, source: str) -> str:
    return f"holdout-{source}-{setting}"


def data_fingerprint(manifests: list[Path]) -> str:
    """Short hash of the photo lists, so results of an older dataset are never reused."""
    digest = hashlib.sha256()
    for manifest in manifests:
        digest.update(manifest.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:FINGERPRINT_LENGTH]


def read_json(path: Path) -> dict[str, Any] | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def validation_score(results: Path, name: str) -> float | None:
    """Field macro F1 (crop given) of the best epoch, or None when the run has not finished."""
    metrics = read_json(results / "runs" / name / "metrics.json")
    return None if metrics is None else metrics["best"]["field_crop_given"]["macro_f1"]


def screen_winner(scores: dict[str, float | None]) -> str:
    """The best challenger on the screening fold if it beats the defaults, else the defaults."""
    if scores.get(DEFAULT) is None:
        raise SystemExit(f"the {DEFAULT} run on fold {SCREEN_FOLD} has not finished; run it again")
    finished = {name: score for name, score in scores.items() if score is not None}
    best = max(finished, key=lambda name: (finished[name], name == DEFAULT))
    return best


def final_setting(challenger: str, scores: dict[str, list[float | None]]) -> str:
    """Keep the challenger only if its average over all folds beats the defaults' average."""
    if challenger == DEFAULT:
        return DEFAULT
    both = scores[challenger] + scores[DEFAULT]
    if any(score is None for score in both):
        return DEFAULT
    return challenger if mean(scores[challenger]) > mean(scores[DEFAULT]) else DEFAULT


class Experiments:
    def __init__(
        self,
        args: argparse.Namespace,
        run: Callable[..., Any] = subprocess.run,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.args = args
        self.run = run
        self.clock = clock
        manifests = [args.train_manifest, args.test_manifest]
        self.results = args.results / f"data-{data_fingerprint(manifests)}"
        self.results.mkdir(parents=True, exist_ok=True)
        self.failures: list[str] = []

    def step(self, title: str, script: str, arguments: list[str], done: Path) -> bool:
        """Run one training script unless its result file is already there."""
        if done.is_file():
            log.info("== %s: already done, skipping", title)
            return True
        log.info("== %s: starting", title)
        started = time.monotonic()
        command = [sys.executable, str(TRAINING_DIR / script), *arguments]
        code = self.run(command, cwd=AI_SERVICE_DIR).returncode
        minutes = (time.monotonic() - started) / SECONDS_PER_MINUTE
        if code != 0 or not done.is_file():
            log.error("== %s: FAILED after %.1f minutes, continuing with the rest", title, minutes)
            self.failures.append(title)
            return False
        log.info("== %s: done in %.1f minutes", title, minutes)
        return True

    def evaluate(
        self,
        label: str,
        model: Path,
        folder: str,
        metadata: Path | None = None,
        source: str | None = None,
    ) -> None:
        output = self.results / "test" / folder
        arguments = ["--label", label, "--model-file", str(model), "--output-dir", str(output)]
        arguments += ["--manifest", str(self.args.test_manifest)]
        if metadata is not None:
            arguments += ["--metadata", str(metadata)]
        if source is not None:
            arguments += ["--source", source]
        self.step(f"test {folder}", "eval_field.py", arguments, output / "metrics.json")

    def train(self, name: str, setting: str, validation: list[str], test: bool = True) -> None:
        output = self.results / "runs" / name
        arguments = [
            "--init-weights", str(self.args.init_weights),
            "--field-manifest", str(self.args.train_manifest),
            "--name", name,
            "--output-dir", str(output),
            "--device", self.args.device,
            "--num-workers", str(self.args.num_workers),
            *validation,
            *SETTINGS[setting],
            *shlex.split(self.args.train_extra),
        ]  # fmt: skip
        done = self.step(f"train {name}", "finetune.py", arguments, output / "metrics.json")
        if done and test:
            self.evaluate(name, output / "model.onnx", name)

    def train_fold(self, setting: str, fold: int) -> None:
        self.train(fold_run(setting, fold), setting, ["--val-fold", str(fold)])

    def screen_scores(self) -> dict[str, float | None]:
        return {
            setting: validation_score(self.results, fold_run(setting, SCREEN_FOLD))
            for setting in SETTINGS
        }

    def chosen(self) -> tuple[str, str]:
        """(best challenger of the screening, setting kept after the confirmation)."""
        challenger = screen_winner(self.screen_scores())
        folds = (SCREEN_FOLD, *CONFIRM_FOLDS)
        scores = {
            setting: [validation_score(self.results, fold_run(setting, fold)) for fold in folds]
            for setting in (DEFAULT, challenger)
        }
        return challenger, final_setting(challenger, scores)

    def baselines(self) -> None:
        for label, model in self.args.baseline:
            self.evaluate(label, model, f"baseline-{label}")

    def screen(self) -> None:
        for setting in SETTINGS:
            self.train_fold(setting, SCREEN_FOLD)

    def confirm(self) -> None:
        challenger = screen_winner(self.screen_scores())
        log.info("screening winner: %s", challenger)
        for setting in dict.fromkeys((DEFAULT, challenger)):
            for fold in CONFIRM_FOLDS:
                self.train_fold(setting, fold)

    def holdout(self) -> None:
        setting = self.chosen()[1]
        log.info("setting kept: %s", setting)
        for source in HOLDOUT_SOURCES:
            name = holdout_run(setting, source)
            self.train(name, setting, ["--holdout-source", source])
            model = self.results / "runs" / name / "model.onnx"
            if model.is_file():
                self.evaluate(name, model, f"{name}-only-{source}", source=source)

    def minutes_left(self) -> float:
        """Training time left before the deadline, keeping time to calibrate and test."""
        return (self.args.deadline - self.clock()) / SECONDS_PER_MINUTE - FINISHING_MINUTES

    def timed(self) -> None:
        """As many settings as fit before --deadline, then the best one, calibrated and tested."""
        if self.args.deadline is None:
            raise SystemExit("--stage timed needs --deadline")
        for setting in TIMED_ORDER:
            name = fold_run(setting, SCREEN_FOLD)
            left = self.minutes_left()
            if setting != DEFAULT and left < SHORTEST_RUN_MINUTES:
                log.info("== %.0f minutes left, not starting %s", max(left, 0), name)
                continue
            limit = ["--max-minutes", f"{max(left, SHORTEST_RUN_MINUTES):.0f}"]
            self.train(name, setting, ["--val-fold", str(SCREEN_FOLD), *limit], test=False)
        winner = screen_winner(self.screen_scores())
        self.final(winner)
        self.baselines()
        text = render_summary(self.results, winner, winner, confirmed=False)
        (self.results / "summary.md").write_text(text, encoding="utf-8")
        log.info("\n%s\nSaved to %s", text, self.results / "summary.md")

    def final(self, setting: str | None = None) -> None:
        name = fold_run(setting or self.chosen()[1], SCREEN_FOLD)
        model = self.results / "runs" / name / "model.onnx"
        output = self.results / "calibration"
        arguments = [
            "--label", name,
            "--model-file", str(model),
            "--manifest", str(self.args.train_manifest),
            "--fit-folds", str(SCREEN_FOLD),
            "--report-folds", str(SCREEN_FOLD),
            "--output-dir", str(output / name),
        ]  # fmt: skip
        calibrated = output / name / "metadata_calibrated.json"
        if self.step(f"calibrate {name}", "calibrate_field.py", arguments, calibrated):
            self.evaluate(f"{name}-calibrated", model, f"{name}-calibrated", metadata=calibrated)
            self.collect_final_model(name, calibrated)

    def collect_final_model(self, name: str, metadata: Path) -> None:
        folder = self.results / "final-model"
        folder.mkdir(exist_ok=True)
        for source in ("best.pt", "model.onnx", "metrics.json"):
            shutil.copyfile(self.results / "runs" / name / source, folder / source)
        shutil.copyfile(metadata, folder / "metadata_calibrated.json")
        (folder / "run.txt").write_text(name + "\n", encoding="utf-8")

    def summary(self) -> None:
        challenger, setting = self.chosen()
        text = render_summary(self.results, challenger, setting)
        (self.results / "summary.md").write_text(text, encoding="utf-8")
        log.info("\n%s\nSaved to %s", text, self.results / "summary.md")


def percent(value: float | None) -> str:
    return "-" if value is None else f"{PERCENT * value:.1f} %"


def test_rows(results: Path) -> list[str]:
    lines = [
        "| Model | Photos | Accuracy | Macro F1 | Macro F1, crop unknown | Calibration error "
        "| False wrong-crop alarms | Wrong crop detected |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for path in sorted((results / "test").glob("*/metrics.json")):
        metrics = json.loads(path.read_text(encoding="utf-8"))
        given, check = metrics["crop_given"], metrics["crop_check"]
        cells = [
            path.parent.name,
            str(metrics["photos"]),
            percent(given["accuracy"]),
            percent(given["macro_f1"]),
            percent(metrics["crop_unknown"]["macro_f1"]),
            percent(metrics["confidence"]["calibration_error"]),
            percent(check["false_alarm_rate"]),
            percent(check["wrong_crop_detection_rate"]),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def validation_rows(results: Path) -> list[str]:
    lines = [
        "| Run | Validated on | Best epoch | Field macro F1 | Lab macro F1 |",
        "|---|---|---|---|---|",
    ]
    for path in sorted((results / "runs").glob("*/metrics.json")):
        metrics = json.loads(path.read_text(encoding="utf-8"))
        best = metrics["best"]
        lines.append(
            f"| {path.parent.name} | {metrics['validation']} | {metrics['best_epoch']} | "
            f"{percent(best['field_crop_given']['macro_f1'])} | "
            f"{percent(best['lab']['macro_f1'])} |"
        )
    return lines


def average_lines(results: Path, challenger: str) -> list[str]:
    lines = []
    for setting in dict.fromkeys((DEFAULT, challenger)):
        scores = [
            validation_score(results, fold_run(setting, fold))
            for fold in (SCREEN_FOLD, *CONFIRM_FOLDS)
        ]
        finished = [score for score in scores if score is not None]
        each = ", ".join(percent(score) for score in scores)
        average = percent(mean(finished)) if finished else "-"
        lines.append(f"- **{setting}:** folds 0, 1, 2: {each}. Average {average}.")
    return lines


def render_summary(results: Path, challenger: str, setting: str, confirmed: bool = True) -> str:
    confirmation = [
        f"- Setting kept after confirmation: **{setting}**.",
        "",
        "## Confirmation",
        "",
        *average_lines(results, challenger),
    ]
    lines = [
        "# Fine-tuning experiments",
        "",
        f"- Final model: **{fold_run(setting, SCREEN_FOLD)}**, calibrated, in `final-model/`.",
        f"- Best on the screening fold: **{challenger}**.",
        *(confirmation if confirmed else ["- Chosen on fold 0 only (time limit)."]),
        "",
        "## Validation (field_train, used to choose)",
        "",
        *validation_rows(results),
        "",
        "## Test photos (field_test, never used to choose; crop given unless said)",
        "",
        "Rows ending in `-only-<source>` hold only that source's test photos, from a model that "
        "never trained on that source.",
        "",
        *test_rows(results),
        "",
    ]
    return "\n".join(lines)


def parse_baseline(text: str) -> tuple[str, Path]:
    label, separator, path = text.partition("=")
    if not separator or not label or not path:
        raise argparse.ArgumentTypeError("use label=path/to/model.onnx")
    return label, Path(path).resolve()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--init-weights", type=Path, required=True)
    parser.add_argument("--baseline", type=parse_baseline, action="append", default=[])
    parser.add_argument("--stage", choices=(*STAGES, TIMED, "all"), default="all")
    parser.add_argument("--deadline", type=float, default=None, help="Unix time, for timed")
    parser.add_argument(
        "--train-manifest", type=Path, default=DATASETS / "field_train_manifest.csv"
    )
    parser.add_argument("--test-manifest", type=Path, default=DATASETS / "field_test_manifest.csv")
    parser.add_argument("--device", default="cuda", choices=["auto", "cpu", "cuda"])
    parser.add_argument("--num-workers", type=int, default=2)
    parser.add_argument("--train-extra", default="", help="more finetune.py flags, for a dry run")
    args = parser.parse_args(argv)
    for name in ("results", "init_weights", "train_manifest", "test_manifest"):
        setattr(args, name, getattr(args, name).resolve())
    return args


def main() -> None:
    args = parse_args()
    experiments = Experiments(args)
    log.info("results folder: %s", experiments.results)
    for stage in STAGES if args.stage == "all" else (args.stage,):
        log.info("\n######## stage: %s ########", stage)
        getattr(experiments, stage)()
    if experiments.failures:
        raise SystemExit(f"failed steps: {experiments.failures}. Run the same command to retry.")


if __name__ == "__main__":
    main()
