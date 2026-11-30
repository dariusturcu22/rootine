from collections.abc import Callable

from app.weather.daily_summary import DailySummary, RuleResult
from app.weather.rules import foliar_wetness, gubler_thomas, hutton, mills, spotts, tomcast

WeatherRule = Callable[[list[DailySummary]], RuleResult]

# Names here must match the weather_rule column in labels.csv and crops.json.
WEATHER_RULES: dict[str, WeatherRule] = {
    "foliar_wetness": foliar_wetness.assess,
    "gubler_thomas": gubler_thomas.assess,
    "hutton": hutton.assess,
    "mills": mills.assess,
    "spotts": spotts.assess,
    "tomcast": tomcast.assess,
}
