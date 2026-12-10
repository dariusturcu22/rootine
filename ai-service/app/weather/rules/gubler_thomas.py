from app.weather.daily_summary import DailySummary, RuleResult

FAVORABLE_HOURS_REQUIRED = 6
EXTREME_HEAT_C = 35.0
INITIATION_DAYS_REQUIRED = 3

DAILY_INCREASE = 20
DAILY_DECAY = 10
HEAT_PENALTY = 10

HIGH_THRESHOLD = 75
MEDIUM_THRESHOLD = 40


def is_favorable_day(day: DailySummary) -> bool:
    """Return True if the day had >= 6 continuous hours in the 21-30 C mildew band."""
    return day.longest_continuous_temp_21_30 >= FAVORABLE_HOURS_REQUIRED


def has_extreme_heat(day: DailySummary) -> bool:
    """Return True if daily peak temperature reached >= 35 C (inhibits conidia)."""
    return day.max_temp_c is not None and day.max_temp_c >= EXTREME_HEAT_C


def _compute_index_stats(days: list[DailySummary]) -> tuple[int, int, int, int]:
    """Simulate Gubler-Thomas index; return (index, favorable_days, max_streak, heat_days)."""
    index = 0
    streak = 0
    max_streak = 0
    favorable_days = 0
    heat_days = 0
    established = False

    for day in days:
        favorable = is_favorable_day(day)
        hot = has_extreme_heat(day)
        favorable_days += int(favorable)
        heat_days += int(hot)
        streak = streak + 1 if favorable else 0
        max_streak = max(max_streak, streak)

        if established:
            index += DAILY_INCREASE if favorable else -DAILY_DECAY
        elif favorable:
            established = streak >= INITIATION_DAYS_REQUIRED
            index = min(streak, INITIATION_DAYS_REQUIRED) * DAILY_INCREASE
        else:
            index = max(0, index - DAILY_DECAY)

        if hot:
            index -= HEAT_PENALTY
        index = max(0, min(100, index))

    return index, favorable_days, max_streak, heat_days


def assess(days: list[DailySummary]) -> RuleResult:
    """Powdery mildew risk using the UC Davis Gubler-Thomas risk index.

    Tracks consecutive days with >= 6 continuous hours between 21 C and 30 C:
    - 3 consecutive favorable days initiate epidemic risk (index = 60).
    - Once initiated, each favorable day adds +20 and each unfavorable day subtracts 10.
    - Extreme heat (>= 35 C) subtracts 10 points for that day.
    - Index is clamped to [0, 100] and mapped to low (<40), medium (40..74), high (>=75).

    Sources:
    - Gubler, W. D. et al. (1999), "Control of powdery mildew using the UC Davis
      powdery mildew risk index", APSnet Features.
    """
    if not days:
        return RuleResult(
            level="low",
            risk_index=0,
            reason="insufficient weather data to evaluate powdery mildew risk",
        )

    index, favorable_days, max_consecutive, heat_days = _compute_index_stats(days)
    day_word = "day" if favorable_days == 1 else "days"

    if index >= HIGH_THRESHOLD:
        return RuleResult(
            level="high",
            risk_index=index,
            reason=(
                f"{favorable_days} favorable {day_word} with ≥ {FAVORABLE_HOURS_REQUIRED}h "
                f"in 21–30 °C (index {index}/100, {max_consecutive}-day streak)"
            ),
        )
    if index >= MEDIUM_THRESHOLD:
        heat_note = f", tempered by {heat_days} hot days ≥ 35 °C" if heat_days > 0 else ""
        return RuleResult(
            level="medium",
            risk_index=index,
            reason=(
                f"powdery mildew index at {index}/100 ({favorable_days} favorable {day_word} "
                f"in 21–30 °C{heat_note})"
            ),
        )
    if favorable_days > 0:
        reason = (
            f"only {favorable_days} favorable {day_word} in 21–30 °C "
            f"(index {index}/100, below epidemic initiation)"
        )
    else:
        reason = f"no days with ≥ {FAVORABLE_HOURS_REQUIRED} continuous hours in 21–30 °C"
    return RuleResult(level="low", risk_index=index, reason=reason)
