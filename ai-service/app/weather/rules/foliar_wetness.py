from app.weather.daily_summary import DailySummary, RuleResult

MIN_INFECT_TEMP_C = 10.0
OPT_LOW_TEMP_C = 15.0
OPT_HIGH_TEMP_C = 28.0
MAX_INFECT_TEMP_C = 32.0

OPT_MODERATE_HOURS = 6
OPT_STRONG_HOURS = 12
SUBOPT_MODERATE_HOURS = 10
SUBOPT_STRONG_HOURS = 16

RAIN_SPLASH_MM = 2.0
RAIN_SPLASH_MIN_HOURS = 4

STRONG_DAY_SEVERITY = 2
HIGH_STRONG_DAYS = 2
HIGH_TOTAL_SEVERITY = 5
MEDIUM_TOTAL_SEVERITY = 2


def daily_wetness_severity(day: DailySummary) -> int:
    """Return daily foliar infection severity (0=none, 1=moderate, 2=strong).

    Generic leaf-wetness/temperature infection model for foliar fungal blights,
    leaf spots, and rain-splashed bacterial spots (corn, peach, pepper, strawberry).
    """
    temp = day.mean_temp_during_wet_hours
    wet_hours = day.longest_continuous_wet_run
    if temp is None or wet_hours == 0:
        return 0
    if temp < MIN_INFECT_TEMP_C or temp > MAX_INFECT_TEMP_C:
        return 0

    if OPT_LOW_TEMP_C <= temp <= OPT_HIGH_TEMP_C:
        if wet_hours >= OPT_STRONG_HOURS:
            severity = STRONG_DAY_SEVERITY
        elif wet_hours >= OPT_MODERATE_HOURS:
            severity = 1
        else:
            severity = 0
    elif wet_hours >= SUBOPT_STRONG_HOURS:
        severity = STRONG_DAY_SEVERITY
    elif wet_hours >= SUBOPT_MODERATE_HOURS:
        severity = 1
    else:
        severity = 0

    if (
        day.total_precip >= RAIN_SPLASH_MM
        and wet_hours >= RAIN_SPLASH_MIN_HOURS
        and severity < STRONG_DAY_SEVERITY
    ):
        severity += 1

    return severity


def assess(days: list[DailySummary]) -> RuleResult:
    """Assess general foliar disease risk from warm continuous leaf-wetness periods.

    Sources:
    - Magarey, R. D., Sutton, T. B., & Thayer, C. L. (2005), "A simple generic
      infection model for foliar fungal plant pathogens", Phytopathology 95: 92-100.
    """
    if not days:
        return RuleResult(
            level="low",
            risk_index=0,
            reason="insufficient weather data to evaluate foliar disease risk",
        )

    scored = [(daily_wetness_severity(day), day) for day in days]
    severities = [sev for sev, _ in scored]
    total_severity = sum(severities)
    strong_days = sum(1 for sev in severities if sev >= STRONG_DAY_SEVERITY)
    active_days = sum(1 for sev in severities if sev > 0)
    _, peak_day = max(scored, key=lambda item: (item[0], item[1].longest_continuous_wet_run))
    peak_temp = peak_day.mean_temp_during_wet_hours or 0.0

    if strong_days >= HIGH_STRONG_DAYS or total_severity >= HIGH_TOTAL_SEVERITY:
        extra = min(25, max(0, total_severity - 3) * 5)
        return RuleResult(
            level="high",
            risk_index=min(100, 75 + extra),
            reason=(
                f"{active_days} favorable wet periods peaking at "
                f"{peak_day.longest_continuous_wet_run}h continuous wetness at {peak_temp:.0f} °C"
            ),
        )

    if strong_days >= 1 or total_severity >= MEDIUM_TOTAL_SEVERITY:
        extra = min(34, max(0, total_severity - 1) * 10)
        period_word = "period" if active_days == 1 else "periods"
        return RuleResult(
            level="medium",
            risk_index=40 + extra,
            reason=(
                f"{active_days} wet {period_word} favorable for foliar infection "
                f"(peak {peak_day.longest_continuous_wet_run}h at {peak_temp:.0f} °C)"
            ),
        )

    if total_severity == 1:
        return RuleResult(
            level="low",
            risk_index=25,
            reason=(
                f"1 brief wet period ({peak_day.longest_continuous_wet_run}h at "
                f"{peak_temp:.0f} °C), below medium risk threshold"
            ),
        )

    return RuleResult(
        level="low",
        risk_index=5,
        reason="no sustained leaf-wetness period above infection thresholds",
    )
