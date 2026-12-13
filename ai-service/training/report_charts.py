"""Draw the ML-29 charts and fill the results table of the report from results.json.

Run from the ai-service folder:
    python training/report_charts.py
"""

import argparse
import json
import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
MODEL_DIR = AI_SERVICE_DIR / "models" / "plant-v1"
RESULTS = MODEL_DIR / "outputs_ml29" / "results.json"
DOCS = AI_SERVICE_DIR.parent / "docs" / "ml"
REPORT = DOCS / "model-comparison.md"
TABLE_START = "<!-- results-table:start -->"
TABLE_END = "<!-- results-table:end -->"
CROPS_START = "<!-- crop-table:start -->"
CROPS_END = "<!-- crop-table:end -->"
RELEASES = ("v0.2.0", "v0.3.0-calibrated", "v0.3.1")
CURRENT_KEY = "v0.3.1-224"

BLUE = "#2a78d6"
ORANGE = "#eb6834"
INK = "#191919"
MUTED = "#666666"
GRID = "#e5e5e5"
DPI = 160
BAR = 0.38
PERCENT = 100

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("report_charts")


def label(result: dict) -> str:
    if result["key"] == CURRENT_KEY:
        return "v0.3.1 in production"
    weights = result["weights"].replace("ImageNet-", "").split(" ")[0]
    return f"{result['model']} {result['size']} · {weights} · r{result['round']}"


def chosen(results: list[dict]) -> dict:
    """The winner by the validation photos; the test photos never choose a model."""
    scored = [result for result in results if result["validation_macro_f1"] is not None]
    return max(scored, key=lambda result: result["validation_macro_f1"])


def canvas(title: str, width: float, height: float) -> tuple[Figure, Axes]:
    figure, axes = plt.subplots(figsize=(width, height), dpi=DPI)
    axes.set_title(title, loc="left", color=INK, fontsize=12, pad=12)
    axes.spines[["top", "right"]].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color(GRID)
    axes.tick_params(colors=MUTED, labelsize=8, length=0)
    axes.set_axisbelow(True)
    return figure, axes


def save(figure: Figure, path: Path) -> None:
    figure.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def accuracy_chart(results: list[dict], path: Path) -> None:
    ordered = sorted(results, key=lambda result: result["field"]["accuracy"])
    figure, axes = canvas("Field test, crop given (%)", 9, 0.5 * len(ordered) + 1.2)
    series = (("accuracy", "Accuracy", BLUE, BAR / 2), ("macro_f1", "Macro F1", ORANGE, -BAR / 2))
    for field, name, colour, shift in series:
        values = [result["field"][field] * PERCENT for result in ordered]
        rows = [row + shift for row in range(len(ordered))]
        bars = axes.barh(rows, values, BAR - 0.04, color=colour, label=name)
        axes.bar_label(bars, fmt="%.1f", padding=3, fontsize=7, color=MUTED)
    axes.set_yticks(range(len(ordered)), [label(result) for result in ordered])
    axes.set_xlim(0, PERCENT)
    axes.xaxis.grid(True, color=GRID)
    axes.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.05), ncols=2)
    save(figure, path)


def tradeoff_chart(results: list[dict], path: Path) -> None:
    timed = [result for result in results if result["speed"] is not None]
    figure, axes = canvas("Accuracy against time per photo (one CPU thread)", 9, 6)
    ordered = sorted(timed, key=lambda result: result["field"]["accuracy"], reverse=True)
    for number, result in enumerate(ordered, start=1):
        colour = ORANGE if result["key"] == CURRENT_KEY else BLUE
        point = (result["speed"]["one_thread_ms"], result["field"]["accuracy"] * PERCENT)
        axes.scatter(*point, s=190, color=colour, edgecolors="white", linewidths=2, zorder=3)
        axes.annotate(str(number), point, ha="center", va="center", color="white", fontsize=7)
    key = "\n".join(
        f"{number:>2}  {label(result)} · {result['speed']['model_mb']:.0f} MB"
        for number, result in enumerate(ordered, start=1)
    )
    axes.text(1.02, 1, key, transform=axes.transAxes, va="top", fontsize=8, color=INK)
    axes.set_xlabel("milliseconds per 12 MP photo, preprocessing included", color=MUTED, fontsize=8)
    axes.set_ylabel("field accuracy (%)", color=MUTED, fontsize=8)
    axes.grid(True, color=GRID)
    save(figure, path)


def crop_chart(current: dict, winner: dict, path: Path) -> None:
    crops = list(current["field"]["per_crop_accuracy"])
    figure, axes = canvas("Accuracy per crop on field photos (%)", 9, 4)
    for result, colour, shift in ((current, ORANGE, -BAR / 2), (winner, BLUE, BAR / 2)):
        values = [result["field"]["per_crop_accuracy"][crop] * PERCENT for crop in crops]
        columns = [column + shift for column in range(len(crops))]
        bars = axes.bar(columns, values, BAR - 0.04, color=colour, label=label(result))
        axes.bar_label(bars, fmt="%.0f", padding=2, fontsize=7, color=MUTED)
    axes.set_xticks(range(len(crops)), crops)
    axes.set_ylim(0, PERCENT + 8)
    axes.yaxis.grid(True, color=GRID)
    axes.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncols=2)
    save(figure, path)


def history_chart(winner: dict, models: Path, path: Path) -> None:
    steps = []
    for release in RELEASES:
        report = models / f"outputs_field_{release}" / "metrics.json"
        steps.append((release.split("-")[0], json.loads(report.read_text())["crop_given"]))
    steps.append((f"{winner['model']}\n{winner['size']} (ML-29)", winner["field"]))
    figure, axes = canvas("Accuracy on the same 1291 field photos (%)", 7, 4)
    bars = axes.bar(
        [name for name, _ in steps],
        [scores["accuracy"] * PERCENT for _, scores in steps],
        0.6,
        color=BLUE,
    )
    axes.bar_label(bars, fmt="%.1f", padding=2, fontsize=9, color=INK)
    axes.set_ylim(0, PERCENT)
    axes.yaxis.grid(True, color=GRID)
    save(figure, path)


def table(results: list[dict]) -> str:
    lines = [
        "| Model | Machine | Validation F1 | Field accuracy | Field macro F1 | Crop unknown "
        "| Lab accuracy | Size | Time, 1 thread | Memory |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for result in sorted(results, key=lambda item: item["field"]["accuracy"], reverse=True):
        field, speed, lab = result["field"], result["speed"], result["lab"]
        validation = result["validation_macro_f1"]
        cells = [
            label(result),
            result["machine"],
            "-" if validation is None else f"{validation:.1%}",
            f"{field['accuracy']:.1%}",
            f"{field['macro_f1']:.1%}",
            f"{field['crop_unknown_accuracy']:.1%}",
            "-" if lab is None else f"{lab['accuracy']:.1%}",
            "-" if speed is None else f"{speed['model_mb']:.0f} MB",
            "-" if speed is None else f"{speed['one_thread_ms']:.0f} ms",
            "-" if speed is None else f"{speed['peak_memory_mb']:.0f} MB",
        ]
        lines.append(f"| {' | '.join(cells)} |")
    return "\n".join(lines)


def crop_table(results: list[dict]) -> str:
    """Accuracy per crop, laboratory and field; a dash where there are no photos."""
    ordered = sorted(results, key=lambda item: item["field"]["accuracy"], reverse=True)
    lab_scores = [(item["lab"] or {}).get("per_crop_accuracy", {}) for item in ordered]
    crops = sorted({crop for scores in lab_scores for crop in scores})
    lines = [f"| Model | {' | '.join(crops)} |", "|---" * (len(crops) + 1) + "|"]
    for result, lab in zip(ordered, lab_scores, strict=True):
        field = result["field"]["per_crop_accuracy"]
        cells = [
            " / ".join(
                f"{scores[crop] * PERCENT:.0f}" if crop in scores else "-"
                for scores in (lab, field)
            )
            for crop in crops
        ]
        lines.append(f"| {label(result)} | {' | '.join(cells)} |")
    return "\n".join(lines)


def fill_table(report: Path, content: str, start: str = TABLE_START, end: str = TABLE_END) -> None:
    text = report.read_text(encoding="utf-8")
    before, rest = text.split(start)
    _, after = rest.split(end)
    report.write_text(f"{before}{start}\n{content}\n{end}{after}", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument("--models", type=Path, default=MODEL_DIR)
    parser.add_argument("--report", type=Path, default=REPORT)
    args = parser.parse_args()
    results = json.loads(args.results.read_text(encoding="utf-8"))
    current = next(result for result in results if result["key"] == CURRENT_KEY)
    winner = chosen(results)
    figures = args.report.parent / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    accuracy_chart(results, figures / "accuracy.png")
    tradeoff_chart(results, figures / "tradeoff.png")
    crop_chart(current, winner, figures / "per-crop.png")
    history_chart(winner, args.models, figures / "history.png")
    fill_table(args.report, table(results))
    fill_table(args.report, crop_table(results), CROPS_START, CROPS_END)
    log.info("%d models in %s, chosen by validation: %s", len(results), args.report, label(winner))


if __name__ == "__main__":
    main()
