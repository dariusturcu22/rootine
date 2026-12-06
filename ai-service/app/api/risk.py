from datetime import UTC, datetime
from typing import cast

import httpx
from fastapi import APIRouter, HTTPException, Request

from app.schemas import DiseaseRisk, RiskLevel, RiskRequest, RiskResponse
from app.weather.daily_summary import DailySummary, RuleResult, summarize_days
from app.weather.registry import WEATHER_RULES

router = APIRouter()

LEVEL_PRIORITY: dict[str, int] = {
    "not_modelled": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
}


def _format_reason(
    crop: str,
    level: RiskLevel,
    diseases: list[DiseaseRisk],
    rule_reasons: dict[str, str],
) -> str:
    """Build a concise, plain-text explanation of the computed weather risk."""
    if not diseases:
        return f"Insufficient hourly weather data to evaluate disease risk for {crop}."

    grouped: dict[str, list[DiseaseRisk]] = {}
    for disease in diseases:
        grouped.setdefault(disease.model, []).append(disease)

    ordered_groups = sorted(
        grouped.items(),
        key=lambda item: (
            max(LEVEL_PRIORITY.get(d.level, 0) for d in item[1]),
            max(d.risk_index for d in item[1]),
        ),
        reverse=True,
    )

    segments: list[str] = []
    for model_name, group in ordered_groups:
        disease_names = ", ".join(d.disease.replace("_", " ") for d in group)
        detail = rule_reasons.get(model_name)
        if detail:
            segments.append(f"{disease_names}: {detail}")
        else:
            top = max(group, key=lambda d: d.risk_index)
            segments.append(f"{disease_names} ({top.level}, {top.risk_index}/100)")

    return f"{level.capitalize()} {crop} risk — {'; '.join(segments)}."


def _evaluate_crop_diseases(
    crop: str,
    labels: list,
    allowed_rules: list[str],
    hourly: dict,
) -> tuple[list[DiseaseRisk], dict[str, str]]:
    """Evaluate all diseases of a crop that have an active weather rule."""
    rule_cache: dict[str, RuleResult] = {}
    days_cache: dict[float, list[DailySummary]] = {}
    results: list[DiseaseRisk] = []
    rule_reasons: dict[str, str] = {}
    seen: set[tuple[str, str]] = set()

    for label in labels:
        if label.crop != crop or not label.weather_rule or label.weather_rule == "none":
            continue
        rule_name = label.weather_rule
        if rule_name not in allowed_rules or rule_name not in WEATHER_RULES:
            continue
        if (label.disease, rule_name) in seen:
            continue
        seen.add((label.disease, rule_name))

        rh_threshold = 85.0 if rule_name == "spotts" else 90.0
        if rh_threshold not in days_cache:
            days_cache[rh_threshold] = summarize_days(hourly, rh_threshold=rh_threshold)

        if rule_name not in rule_cache:
            rule_cache[rule_name] = WEATHER_RULES[rule_name](days_cache[rh_threshold])

        res = rule_cache[rule_name]
        if res.reason:
            rule_reasons[rule_name] = res.reason
        results.append(
            DiseaseRisk(
                disease=label.disease,
                model=rule_name,
                level=cast(RiskLevel, res.level),
                risk_index=res.risk_index,
            )
        )
    return results, rule_reasons


@router.post("/v1/risk", response_model=RiskResponse)
async def risk(body: RiskRequest, request: Request) -> RiskResponse:
    state = request.app.state
    config = state.crops.get(body.crop)

    if not (config and config.weather_rules):
        reason = (
            "Mock response: no weather model exists for this crop."
            if state.mock
            else f"No weather risk model is configured for crop '{body.crop}'."
        )
        return RiskResponse(
            crop=body.crop,
            level="not_modelled",
            risk_index=0,
            reason=reason,
            diseases=[],
            generated_at=datetime.now(UTC),
        )

    if state.mock:
        return RiskResponse(
            crop=body.crop,
            level="medium",
            risk_index=42,
            reason="Mock response: fixed medium risk, real weather rules are not implemented yet.",
            diseases=[
                DiseaseRisk(disease="late_blight", model="hutton", level="medium", risk_index=42)
            ],
            generated_at=datetime.now(UTC),
        )

    try:
        hourly = await state.weather_client.fetch_hourly(
            latitude=body.latitude,
            longitude=body.longitude,
            replay_date=body.replay_date,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to fetch weather data from Open-Meteo: {exc}",
        ) from exc

    diseases, rule_reasons = _evaluate_crop_diseases(
        body.crop, state.labels, config.weather_rules, hourly
    )

    if not diseases:
        return RiskResponse(
            crop=body.crop,
            level="not_modelled",
            risk_index=0,
            reason=f"No active weather rules matched for crop '{body.crop}'.",
            diseases=[],
            generated_at=datetime.now(UTC),
        )

    overall_level = max(diseases, key=lambda d: LEVEL_PRIORITY.get(d.level, 0)).level
    overall_index = max(d.risk_index for d in diseases)

    return RiskResponse(
        crop=body.crop,
        level=overall_level,
        risk_index=overall_index,
        reason=_format_reason(body.crop, overall_level, diseases, rule_reasons),
        diseases=diseases,
        generated_at=datetime.now(UTC),
    )
