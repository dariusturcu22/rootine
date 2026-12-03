import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from run_experiments import (  # noqa: E402
    SETTINGS,
    Experiments,
    data_fingerprint,
    final_setting,
    parse_args,
    screen_winner,
)


def test_screen_winner_needs_to_beat_the_defaults():
    assert screen_winner({"default": 0.5, "nozoom": 0.6, "lrlow": 0.55}) == "nozoom"
    assert screen_winner({"default": 0.5, "nozoom": 0.5}) == "default"
    assert screen_winner({"default": 0.5, "nozoom": None}) == "default"


def test_screen_winner_needs_the_default_run():
    with pytest.raises(SystemExit):
        screen_winner({"default": None, "nozoom": 0.6})


def test_final_setting_uses_the_average_over_folds():
    lucky = {"default": [0.5, 0.6, 0.6], "nozoom": [0.58, 0.5, 0.5]}
    real = {"default": [0.5, 0.6, 0.6], "nozoom": [0.6, 0.62, 0.61]}
    assert final_setting("nozoom", lucky) == "default"
    assert final_setting("nozoom", real) == "nozoom"


def test_final_setting_keeps_the_defaults_when_a_run_is_missing():
    scores = {"default": [0.5, 0.5, 0.5], "nozoom": [0.9, None, 0.9]}
    assert final_setting("nozoom", scores) == "default"


def test_fingerprint_follows_the_photo_lists_not_the_line_endings(tmp_path):
    unix, windows, other = tmp_path / "a.csv", tmp_path / "b.csv", tmp_path / "c.csv"
    unix.write_bytes(b"path\na.jpg\n")
    windows.write_bytes(b"path\r\na.jpg\r\n")
    other.write_bytes(b"path\nb.jpg\n")
    assert data_fingerprint([unix]) == data_fingerprint([windows])
    assert data_fingerprint([unix]) != data_fingerprint([other])


class FakeScripts:
    """Writes the files the real scripts would write; field50 scores best."""

    def __init__(self, broken: str | None = None) -> None:
        self.calls: list[str] = []
        self.broken = broken

    def __call__(self, command, cwd):
        script = Path(command[1]).name
        options = dict(zip(command[2::2], command[3::2], strict=False))
        output = Path(options["--output-dir"])
        self.calls.append(f"{script} {output.name}")
        if output.name == self.broken:
            return SimpleNamespace(returncode=1)
        output.mkdir(parents=True, exist_ok=True)
        if script == "finetune.py":
            score = 0.8 if output.name.startswith("field50") else 0.7
            best = {"field_crop_given": {"macro_f1": score}, "lab": {"macro_f1": 0.99}}
            metrics = {"best": best, "best_epoch": 3, "validation": "fold"}
            (output / "model.onnx").write_bytes(b"onnx")
            (output / "best.pt").write_bytes(b"pt")
        elif script == "eval_field.py":
            numbers = {"accuracy": 0.5, "macro_f1": 0.4}
            metrics = {
                "photos": 10,
                "crop_given": numbers,
                "crop_unknown": numbers,
                "confidence": {"calibration_error": 0.1},
                "crop_check": {"false_alarm_rate": 0.1, "wrong_crop_detection_rate": 0.9},
            }
        else:
            (output / "metadata_calibrated.json").write_text("{}", encoding="utf-8")
            return SimpleNamespace(returncode=0)
        (output / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
        return SimpleNamespace(returncode=0)


def make_experiments(tmp_path: Path, scripts: FakeScripts) -> Experiments:
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("path\n", encoding="utf-8")
    args = parse_args(
        [
            "--results", str(tmp_path / "results"),
            "--init-weights", str(tmp_path / "best.pt"),
            "--train-manifest", str(manifest),
            "--test-manifest", str(manifest),
            "--baseline", f"v1={tmp_path / 'v1.onnx'}",
        ]
    )  # fmt: skip
    return Experiments(args, run=scripts)


def run_all(experiments: Experiments) -> None:
    for stage in ("baselines", "screen", "confirm", "holdout", "final", "summary"):
        getattr(experiments, stage)()


def test_all_stages_run_eleven_trainings_and_keep_the_winner(tmp_path):
    scripts = FakeScripts()
    experiments = make_experiments(tmp_path, scripts)
    run_all(experiments)
    trainings = [call.split()[1] for call in scripts.calls if call.startswith("finetune.py")]
    assert len(trainings) == len(SETTINGS) + 4 + 2
    assert "field50-f2" in trainings and "holdout-gvlid-field50" in trainings
    assert (experiments.results / "final-model" / "run.txt").read_text().strip() == "field50-f0"
    assert "field50-f0-calibrated" in (experiments.results / "summary.md").read_text()


def test_a_second_run_skips_everything_that_finished(tmp_path):
    run_all(make_experiments(tmp_path, FakeScripts()))
    again = FakeScripts()
    run_all(make_experiments(tmp_path, again))
    assert again.calls == []


def test_a_failed_run_is_reported_and_the_rest_continues(tmp_path):
    scripts = FakeScripts(broken="field50-f1")
    experiments = make_experiments(tmp_path, scripts)
    run_all(experiments)
    assert experiments.failures == ["train field50-f1"]
    assert (experiments.results / "final-model" / "run.txt").read_text().strip() == "default-f0"


@pytest.mark.parametrize(("hours", "trained"), [(10.0, 5), (0.5, 1)])
def test_timed_stage_fits_the_deadline_and_always_gives_a_model(tmp_path, hours, trained):
    scripts = FakeScripts()
    experiments = make_experiments(tmp_path, scripts)
    experiments.clock = lambda: 0.0
    experiments.args.deadline = hours * 3600
    experiments.timed()
    assert sum(call.startswith("finetune.py") for call in scripts.calls) == trained
    winner = "field50-f0" if trained > 1 else "default-f0"
    assert (experiments.results / "final-model" / "run.txt").read_text().strip() == winner
