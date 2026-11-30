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
        return RuleResult(level="low", risk_index=0)

    index = 0
    consecutive_favorable = 0
    established = False

    for day in days:
        favorable = is_favorable_day(day)
        hot = has_extreme_heat(day)

        if not established:
            if favorable:
                consecutive_favorable += 1
                if consecutive_favorable >= INITIATION_DAYS_REQUIRED:
                    established = True
                    index = INITIATION_DAYS_REQUIRED * DAILY_INCREASE
                else:
                    index = consecutive_favorable * DAILY_INCREASE
            else:
                consecutive_favorable = 0
                index = max(0, index - DAILY_DECAY)
        else:
            index += DAILY_INCREASE if favorable else -DAILY_DECAY

        if hot:
            index -= HEAT_PENALTY

        index = max(0, min(100, index))

    if index >= HIGH_THRESHOLD:
        return RuleResult(level="high", risk_index=index)
    if index >= MEDIUM_THRESHOLD:
        return RuleResult(level="medium", risk_index=index)
    return RuleResult(level="low", risk_index=index)
