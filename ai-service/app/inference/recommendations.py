import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RecommendationEntry:
    steps: tuple[str, ...]
    source: str


def load_recommendations(path: Path) -> dict[str, RecommendationEntry]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        label: RecommendationEntry(
            steps=tuple(entry["steps"]),
            source=entry["source"],
        )
        for label, entry in data["recommendations"].items()
    }


def recommendations_for(catalog: dict[str, RecommendationEntry], label: str | None) -> list[str]:
    if not label:
        return []
    entry = catalog.get(label)
    return list(entry.steps) if entry else []
