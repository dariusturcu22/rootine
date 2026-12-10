import asyncio
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.weather.daily_summary import DailySummary, summarize_days
from app.weather.open_meteo_client import OpenMeteoClient
from app.weather.rules import foliar_wetness, gubler_thomas, hutton, mills, spotts, tomcast
from tests.conftest import MODEL_DIR


def _make_day(
    day_offset: int,
    min_temp_c: float = 12.0,
    hours_rh_ge_90: int = 0,
    wet_hours_count: int = 0,
    mean_wet_temp: float | None = None,
    total_precip: float = 0.0,
    max_temp_c: float | None = None,
    longest_continuous_temp_21_30: int = 0,
) -> DailySummary:
    return DailySummary(
        day=date(2026, 6, 1 + day_offset),
        min_temp_c=min_temp_c,
        mean_temp_c=min_temp_c + 5.0,
        hours_rh_ge_90=hours_rh_ge_90,
        total_precip=total_precip,
        wet_hours_count=wet_hours_count,
        mean_temp_during_wet_hours=mean_wet_temp,
        longest_continuous_wet_run=wet_hours_count,
        max_temp_c=max_temp_c,
        longest_continuous_temp_21_30=longest_continuous_temp_21_30,
    )


def test_hutton_high_on_two_consecutive_days():
    days = [
        _make_day(0, min_temp_c=11.0, hours_rh_ge_90=6),
        _make_day(1, min_temp_c=10.5, hours_rh_ge_90=8),
        _make_day(2, min_temp_c=8.0, hours_rh_ge_90=2),
    ]
    res = hutton.assess(days)
    assert res.level == "high"
    assert res.risk_index >= 75


def test_hutton_medium_When_days_are_not_consecutive():
    days = [
        _make_day(0, min_temp_c=12.0, hours_rh_ge_90=7),
        _make_day(1, min_temp_c=7.0, hours_rh_ge_90=2),
        _make_day(2, min_temp_c=13.0, hours_rh_ge_90=6),
    ]
    res = hutton.assess(days)
    assert res.level in {"low", "medium"}
    assert res.risk_index < 75


def test_hutton_low_when_cold_or_dry():
    days = [
        _make_day(0, min_temp_c=8.5, hours_rh_ge_90=10),
        _make_day(1, min_temp_c=9.0, hours_rh_ge_90=12),
    ]
    res = hutton.assess(days)
    assert res.level == "low"
    assert res.risk_index <= 25


def test_tomcast_daily_dsv_brackets():
    assert tomcast.daily_dsv(None, 10) == 0
    assert tomcast.daily_dsv(12.0, 20) == 0
    assert tomcast.daily_dsv(30.0, 20) == 0
    assert tomcast.daily_dsv(15.0, 6) == 0
    assert tomcast.daily_dsv(15.0, 10) == 1
    assert tomcast.daily_dsv(15.0, 18) == 2
    assert tomcast.daily_dsv(15.0, 22) == 3
    assert tomcast.daily_dsv(22.0, 2) == 0
    assert tomcast.daily_dsv(22.0, 4) == 1
    assert tomcast.daily_dsv(22.0, 10) == 2
    assert tomcast.daily_dsv(22.0, 16) == 3
    assert tomcast.daily_dsv(22.0, 22) == 4


def test_tomcast_accumulates_low_medium_high():
    low_days = [_make_day(i, wet_hours_count=2, mean_wet_temp=20.0) for i in range(5)]
    assert tomcast.assess(low_days).level == "low"

    med_days = [_make_day(i, wet_hours_count=10, mean_wet_temp=22.0) for i in range(4)]
    med_res = tomcast.assess(med_days)
    assert med_res.level == "medium"
    assert 35 <= med_res.risk_index < 75

    high_days = [_make_day(i, wet_hours_count=16, mean_wet_temp=22.0) for i in range(6)]
    high_res = tomcast.assess(high_days)
    assert high_res.level == "high"
    assert high_res.risk_index >= 75


def test_summarize_days_carries_wet_period_across_midnight_and_later_spell():
    # Day 1 has 3 wet hours at 21:00..23:00.
    # Day 2 has 2 leading wet hours at 00:00..01:00 AND 4 later wet hours at 10:00..13:00.
    # Carried overnight hours (3) + in-day RH>=90 hours (2 + 4 = 6) = 9 total hours_rh_ge_90.
    times = [f"2026-06-10T{h:02d}:00" for h in range(24)] + [
        f"2026-06-11T{h:02d}:00" for h in range(24)
    ]
    temps = [15.0] * 48
    rhs_day1 = [60.0] * 21 + [92.0, 93.0, 91.0]
    rhs_day2 = [94.0, 92.0] + [55.0] * 8 + [91.0, 93.0, 95.0, 90.0] + [55.0] * 10
    hourly = {
        "hourly": {
            "time": times,
            "temperature_2m": temps,
            "relative_humidity_2m": rhs_day1 + rhs_day2,
            "precipitation": [0.0] * 48,
        }
    }

    summaries = summarize_days(hourly)
    assert len(summaries) == 2
    assert summaries[0].hours_rh_ge_90 == 3
    assert summaries[1].longest_continuous_wet_run == 5
    assert summaries[1].hours_rh_ge_90 == 9
    assert summaries[1].wet_hours_count == 9


def test_summarize_days_handles_missing_temp_and_rh_breaking_wet_run():
    # Hour 2 has temp=None but rh=95.0 -> must still break the wet run!
    times = [f"2026-06-10T{h:02d}:00" for h in range(6)]
    temps = [14.0, 15.0, None, 16.0, 17.0, 18.0]
    rhs = [95.0, 95.0, 95.0, 95.0, 95.0, 95.0]
    hourly = {
        "hourly": {
            "time": times,
            "temperature_2m": temps,
            "relative_humidity_2m": rhs,
            "precipitation": [0.0, None, 1.0, 0.0, 0.0, 0.0],
        }
    }
    summaries = summarize_days(hourly)
    assert len(summaries) == 1
    assert summaries[0].longest_continuous_wet_run == 3
    assert summaries[0].wet_hours_count == 5


@pytest.mark.anyio
async def test_open_meteo_client_retries_on_503():
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(503, text="Service Unavailable")
        return httpx.Response(
            200,
            json={
                "hourly": {
                    "time": ["2026-06-10T00:00"],
                    "temperature_2m": [16.0],
                    "relative_humidity_2m": [92.0],
                    "precipitation": [0.0],
                }
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = OpenMeteoClient(http=http, max_retries=3, retry_delay=0.0)
        payload = await client.fetch_hourly(46.77, 23.59)

    assert attempts == 3
    assert payload["hourly"]["temperature_2m"] == [16.0]


def test_live_risk_endpoint_computes_real_hutton_and_tomcast():
    times = [f"2026-06-{10 + d:02d}T{h:02d}:00" for d in range(3) for h in range(24)]
    hourly_payload = {
        "hourly": {
            "time": times,
            "temperature_2m": [21.0] * len(times),
            "relative_humidity_2m": [94.0] * len(times),
            "precipitation": [0.2] * len(times),
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=hourly_payload)

    settings = Settings(ai_mock=True, model_dir=MODEL_DIR)
    app = create_app(settings)
    with TestClient(app) as client:
        app.state.mock = False
        app.state.weather_client = OpenMeteoClient(
            http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            retry_delay=0.0,
        )
        res = client.post(
            "/v1/risk",
            json={"latitude": 46.77, "longitude": 23.59, "crop": "tomato"},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["crop"] == "tomato"
    assert body["level"] == "high"
    assert body["risk_index"] >= 75
    models_used = {d["model"] for d in body["diseases"]}
    assert models_used == {"hutton", "tomcast"}
    assert "Mock response" not in body["reason"]


def test_mills_daily_severity_brackets():
    assert mills.daily_mills_severity(None, 20) == 0
    assert mills.daily_mills_severity(1.5, 24) == 0
    assert mills.daily_mills_severity(27.0, 24) == 0
    # 6-8 C requires >= 15h light, >= 20h moderate, >= 30h heavy
    assert mills.daily_mills_severity(7.0, 14) == 0
    assert mills.daily_mills_severity(7.0, 16) == 1
    assert mills.daily_mills_severity(7.0, 20) == 2
    assert mills.daily_mills_severity(7.0, 30) == 3
    # Optimal 16-24 C requires >= 9h light, >= 12h moderate, >= 18h heavy
    assert mills.daily_mills_severity(18.0, 8) == 0
    assert mills.daily_mills_severity(18.0, 9) == 1
    assert mills.daily_mills_severity(18.0, 12) == 2
    assert mills.daily_mills_severity(18.0, 18) == 3


def test_mills_assess_low_medium_high():
    # Cold / short wet spells -> low
    low_days = [
        _make_day(0, min_temp_c=4.0, wet_hours_count=5, mean_wet_temp=7.0),
        _make_day(1, min_temp_c=10.0, wet_hours_count=6, mean_wet_temp=18.0),
    ]
    low_res = mills.assess(low_days)
    assert low_res.level == "low"
    assert low_res.risk_index < 40

    # Borderline single light/moderate infection spell (10h at 18 C) -> medium
    med_days = [
        _make_day(0, min_temp_c=14.0, wet_hours_count=10, mean_wet_temp=18.0),
        _make_day(1, min_temp_c=12.0, wet_hours_count=2, mean_wet_temp=15.0),
    ]
    med_res = mills.assess(med_days)
    assert med_res.level == "medium"
    assert 40 <= med_res.risk_index < 75

    # Prolonged warm wet spell (19h continuous at 19 C) -> high
    high_days = [
        _make_day(0, min_temp_c=15.0, wet_hours_count=19, mean_wet_temp=19.0),
        _make_day(1, min_temp_c=14.0, wet_hours_count=12, mean_wet_temp=18.0),
    ]
    high_res = mills.assess(high_days)
    assert high_res.level == "high"
    assert high_res.risk_index >= 75


def test_live_risk_endpoint_computes_real_mills_for_apple():
    times = [f"2026-06-{10 + d:02d}T{h:02d}:00" for d in range(2) for h in range(24)]
    hourly_payload = {
        "hourly": {
            "time": times,
            "temperature_2m": [19.0] * len(times),
            "relative_humidity_2m": [94.0] * len(times),
            "precipitation": [0.4] * len(times),
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=hourly_payload)

    settings = Settings(ai_mock=True, model_dir=MODEL_DIR)
    app = create_app(settings)
    with TestClient(app) as client:
        app.state.mock = False
        app.state.weather_client = OpenMeteoClient(
            http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            retry_delay=0.0,
        )
        res = client.post(
            "/v1/risk",
            json={"latitude": 46.77, "longitude": 23.59, "crop": "apple"},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["crop"] == "apple"
    assert body["level"] == "high"
    assert body["risk_index"] >= 75
    assert [d["model"] for d in body["diseases"]] == ["mills"]
    assert [d["disease"] for d in body["diseases"]] == ["apple_scab"]


def test_spotts_required_wet_hours():
    assert spotts.required_wet_hours(9.0) == 999
    assert spotts.required_wet_hours(10.0) == 24
    assert spotts.required_wet_hours(14.0) == 12
    assert spotts.required_wet_hours(16.0) == 9
    assert spotts.required_wet_hours(19.0) == 8
    assert spotts.required_wet_hours(22.0) == 6  # optimal
    assert spotts.required_wet_hours(28.0) == 9
    assert spotts.required_wet_hours(31.0) == 12
    assert spotts.required_wet_hours(33.0) == 999


def test_spotts_assess_levels():
    # Low: 10 C but only 12h wet (needs 24h)
    low_days = [_make_day(0, min_temp_c=8.0, wet_hours_count=12, mean_wet_temp=10.0)]
    assert spotts.assess(low_days).level == "low"

    # Medium: 22 C (optimal) for 6h wet (needs 6h) -> exactly 1 marginal event
    med_days = [_make_day(0, min_temp_c=18.0, wet_hours_count=6, mean_wet_temp=22.0)]
    assert spotts.assess(med_days).level == "medium"

    # High: 22 C for 14h wet (needs 6h -> excess >= 6) -> High
    high_days = [_make_day(0, min_temp_c=18.0, wet_hours_count=14, mean_wet_temp=22.0)]
    assert spotts.assess(high_days).level == "high"


def test_live_risk_endpoint_computes_spotts_with_85_rh_for_grape():
    times = [f"2026-06-{10 + d:02d}T{h:02d}:00" for d in range(2) for h in range(24)]
    # RH is 86%, which triggers Spotts (>=85%) but wouldn't trigger Hutton (>=90%)
    hourly_payload = {
        "hourly": {
            "time": times,
            "temperature_2m": [22.0] * len(times),
            "relative_humidity_2m": [86.0] * len(times),
            "precipitation": [0.0] * len(times),
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=hourly_payload)

    settings = Settings(ai_mock=True, model_dir=MODEL_DIR)
    app = create_app(settings)
    with TestClient(app) as client:
        app.state.mock = False
        app.state.weather_client = OpenMeteoClient(
            http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            retry_delay=0.0,
        )
        res = client.post(
            "/v1/risk",
            json={"latitude": 46.77, "longitude": 23.59, "crop": "grape"},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["crop"] == "grape"
    assert body["level"] == "high"  # 48 hours at 22C and 86% RH is massive excess
    assert [d["model"] for d in body["diseases"]] == ["spotts"]


def test_summarize_days_tracks_max_temp_and_mildew_band():
    times = [f"2026-06-10T{h:02d}:00" for h in range(12)]
    # 7 continuous hours in [21, 30] followed by a 36 C spike
    temps = [18.0, 22.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 36.0, 25.0, 24.0, 19.0]
    hourly = {
        "hourly": {
            "time": times,
            "temperature_2m": temps,
            "relative_humidity_2m": [60.0] * 12,
            "precipitation": [0.0] * 12,
        }
    }
    summaries = summarize_days(hourly)
    assert len(summaries) == 1
    assert summaries[0].max_temp_c == 36.0
    assert summaries[0].longest_continuous_temp_21_30 == 7


def test_gubler_thomas_levels_and_heat_penalty():
    # Cool / <6h optimal -> low
    low_days = [_make_day(i, max_temp_c=23.0, longest_continuous_temp_21_30=4) for i in range(4)]
    assert gubler_thomas.assess(low_days).level == "low"

    # 3 consecutive favorable days -> initiates at 60 (medium)
    med_days = [_make_day(i, max_temp_c=28.0, longest_continuous_temp_21_30=8) for i in range(3)]
    med_res = gubler_thomas.assess(med_days)
    assert med_res.level == "medium"
    assert med_res.risk_index == 60

    # 4 consecutive favorable days -> 80 (high)
    high_days = [_make_day(i, max_temp_c=28.0, longest_continuous_temp_21_30=8) for i in range(4)]
    high_res = gubler_thomas.assess(high_days)
    assert high_res.level == "high"
    assert high_res.risk_index == 80

    # Extreme heat (>= 35 C) suppresses risk index back down
    heat_suppressed = high_days + [
        _make_day(4, max_temp_c=37.0, longest_continuous_temp_21_30=3),
        _make_day(5, max_temp_c=38.0, longest_continuous_temp_21_30=2),
    ]
    suppressed_res = gubler_thomas.assess(heat_suppressed)
    assert suppressed_res.level == "medium"
    assert suppressed_res.risk_index == 40


def test_foliar_wetness_levels_and_rain_splash():
    # Cold / dry -> low
    low_days = [_make_day(0, wet_hours_count=4, mean_wet_temp=8.0)]
    assert foliar_wetness.assess(low_days).level == "low"

    # 1 strong optimal wet spell (12h at 22 C) -> medium
    med_days = [_make_day(0, wet_hours_count=12, mean_wet_temp=22.0)]
    med_res = foliar_wetness.assess(med_days)
    assert med_res.level == "medium"
    assert 40 <= med_res.risk_index < 75

    # 2 strong optimal wet spells -> high
    high_days = [
        _make_day(0, wet_hours_count=13, mean_wet_temp=21.0),
        _make_day(1, wet_hours_count=14, mean_wet_temp=23.0),
    ]
    high_res = foliar_wetness.assess(high_days)
    assert high_res.level == "high"
    assert high_res.risk_index >= 75

    # Rain splash (>= 2mm + >= 4h wetness) elevates moderate day to strong
    splash_day = _make_day(0, wet_hours_count=6, mean_wet_temp=20.0, total_precip=4.5)
    assert foliar_wetness.daily_wetness_severity(splash_day) == 2


def test_live_risk_endpoint_covers_gubler_thomas_and_foliar_wetness():
    times = [f"2026-06-{10 + d:02d}T{h:02d}:00" for d in range(4) for h in range(24)]
    hourly_payload = {
        "hourly": {
            "time": times,
            "temperature_2m": [24.0] * len(times),
            "relative_humidity_2m": [93.0] * len(times),
            "precipitation": [0.5] * len(times),
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=hourly_payload)

    settings = Settings(ai_mock=True, model_dir=MODEL_DIR)
    app = create_app(settings)
    with TestClient(app) as client:
        app.state.mock = False
        app.state.weather_client = OpenMeteoClient(
            http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            retry_delay=0.0,
        )

        cherry_res = client.post(
            "/v1/risk",
            json={"latitude": 46.77, "longitude": 23.59, "crop": "cherry"},
        )
        assert cherry_res.status_code == 200
        cherry_body = cherry_res.json()
        assert cherry_body["level"] == "high"
        assert [d["model"] for d in cherry_body["diseases"]] == ["gubler_thomas"]

        for crop in ("corn", "peach", "pepper", "strawberry"):
            res = client.post(
                "/v1/risk",
                json={"latitude": 46.77, "longitude": 23.59, "crop": crop},
            )
            assert res.status_code == 200
            body = res.json()
            assert body["level"] == "high"
            assert {d["model"] for d in body["diseases"]} == {"foliar_wetness"}


def test_all_weather_rules_populate_concrete_reasons():
    # Hutton
    hutton_high = hutton.assess(
        [
            _make_day(0, min_temp_c=11.0, hours_rh_ge_90=6),
            _make_day(1, min_temp_c=11.5, hours_rh_ge_90=7),
        ]
    )
    assert "consecutive days" in hutton_high.reason
    assert hutton.assess([_make_day(0, min_temp_c=6.0, hours_rh_ge_90=1)]).reason

    # TOMCAST
    tomcast_high = tomcast.assess(
        [_make_day(i, wet_hours_count=16, mean_wet_temp=22.0) for i in range(6)]
    )
    assert "DSV" in tomcast_high.reason
    assert (
        "no sustained"
        in tomcast.assess([_make_day(0, wet_hours_count=1, mean_wet_temp=10.0)]).reason
    )

    # Mills
    mills_high = mills.assess([_make_day(0, wet_hours_count=19, mean_wet_temp=19.0)])
    assert "19h" in mills_high.reason
    assert "heavy apple scab infection" in mills_high.reason
    assert (
        "no sustained" in mills.assess([_make_day(0, wet_hours_count=1, mean_wet_temp=5.0)]).reason
    )

    # Spotts
    spotts_high = spotts.assess([_make_day(0, wet_hours_count=14, mean_wet_temp=22.0)])
    assert "14h" in spotts_high.reason
    assert spotts.assess([_make_day(0, wet_hours_count=1, mean_wet_temp=8.0)]).reason

    # Gubler-Thomas
    gt_high = gubler_thomas.assess(
        [_make_day(i, max_temp_c=27.0, longest_continuous_temp_21_30=8) for i in range(4)]
    )
    assert "21–30 °C" in gt_high.reason
    assert gubler_thomas.assess(
        [_make_day(0, max_temp_c=18.0, longest_continuous_temp_21_30=0)]
    ).reason

    # Foliar wetness
    fw_high = foliar_wetness.assess(
        [
            _make_day(0, wet_hours_count=13, mean_wet_temp=21.0),
            _make_day(1, wet_hours_count=14, mean_wet_temp=22.0),
        ]
    )
    assert "14h" in fw_high.reason
    assert (
        "no sustained"
        in foliar_wetness.assess([_make_day(0, wet_hours_count=2, mean_wet_temp=8.0)]).reason
    )


def test_live_risk_endpoint_surfaces_plain_text_reason_for_low_and_high():
    times = [f"2026-06-{10 + d:02d}T{h:02d}:00" for d in range(2) for h in range(24)]
    dry_payload = {
        "hourly": {
            "time": times,
            "temperature_2m": [16.0] * len(times),
            "relative_humidity_2m": [45.0] * len(times),
            "precipitation": [0.0] * len(times),
        }
    }

    settings = Settings(ai_mock=True, model_dir=MODEL_DIR)
    app = create_app(settings)
    with TestClient(app) as client:
        app.state.mock = False
        app.state.weather_client = OpenMeteoClient(
            http=httpx.AsyncClient(
                transport=httpx.MockTransport(lambda _req: httpx.Response(200, json=dry_payload))
            ),
            retry_delay=0.0,
        )
        res = client.post(
            "/v1/risk",
            json={"latitude": 46.77, "longitude": 23.59, "crop": "apple"},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["level"] == "low"
    assert body["reason"].startswith("Low apple risk")
    assert "no sustained leaf-wetness period" in body["reason"]


@pytest.mark.anyio
async def test_open_meteo_client_coalesces_concurrent_requests_and_caches_by_rounded_coord():
    upstream_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal upstream_calls
        upstream_calls += 1
        await asyncio.sleep(0.02)
        return httpx.Response(
            200,
            json={
                "hourly": {
                    "time": ["2026-06-10T00:00"],
                    "temperature_2m": [20.0],
                    "relative_humidity_2m": [80.0],
                    "precipitation": [0.0],
                }
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = OpenMeteoClient(http=http, cache_ttl=3600, retry_delay=0.0)
        # 12 concurrent requests across 3 rounded coordinate clusters (4 nearby parcels each)
        coords = [
            (46.771, 23.591),
            (46.772, 23.592),
            (46.773, 23.593),
            (46.774, 23.594),
            (45.651, 25.601),
            (45.652, 25.602),
            (45.653, 25.603),
            (45.654, 25.604),
            (44.431, 26.101),
            (44.432, 26.102),
            (44.433, 26.103),
            (44.434, 26.104),
        ]
        results = await asyncio.gather(*(client.fetch_hourly(lat, lon) for lat, lon in coords))
        assert len(results) == 12
        assert upstream_calls == 3

        # Separate replay_date key triggers a new fetch; repeating it hits cache
        await client.fetch_hourly(46.771, 23.591, replay_date=date(2026, 6, 15))
        await client.fetch_hourly(46.774, 23.594, replay_date=date(2026, 6, 15))
        assert upstream_calls == 4


@pytest.mark.anyio
async def test_live_risk_endpoint_concurrent_multi_parcel_polling():
    upstream_calls = 0
    times = [f"2026-06-{10 + d:02d}T{h:02d}:00" for d in range(3) for h in range(24)]
    wet_payload = {
        "hourly": {
            "time": times,
            "temperature_2m": [22.0] * len(times),
            "relative_humidity_2m": [93.0] * len(times),
            "precipitation": [0.5] * len(times),
        }
    }

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal upstream_calls
        upstream_calls += 1
        await asyncio.sleep(0.02)
        return httpx.Response(200, json=wet_payload)

    settings = Settings(ai_mock=True, model_dir=MODEL_DIR)
    app = create_app(settings)
    parcels = [
        (46.771, 23.591, "tomato"),
        (46.772, 23.592, "potato"),
        (46.773, 23.593, "apple"),
        (46.774, 23.594, "grape"),
        (45.651, 25.601, "cherry"),
        (45.652, 25.602, "corn"),
        (45.653, 25.603, "peach"),
        (45.654, 25.604, "pepper"),
        (44.431, 26.101, "strawberry"),
        (44.432, 26.102, "tomato"),
        (44.433, 26.103, "apple"),
        (44.434, 26.104, "grape"),
    ]

    async with app.router.lifespan_context(app):
        app.state.mock = False
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as upstream_http:
            app.state.weather_client = OpenMeteoClient(
                http=upstream_http, cache_ttl=3600, retry_delay=0.0
            )
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as api_client:
                responses = await asyncio.gather(
                    *(
                        api_client.post(
                            "/v1/risk",
                            json={"latitude": lat, "longitude": lon, "crop": crop},
                        )
                        for lat, lon, crop in parcels
                    )
                )

    assert len(responses) == 12
    assert upstream_calls == 3
    for (_, _, crop), res in zip(parcels, responses, strict=True):
        assert res.status_code == 200
        body = res.json()
        assert body["crop"] == crop
        assert body["level"] in {"low", "medium", "high"}
        assert body["reason"]
        assert "Mock response" not in body["reason"]
