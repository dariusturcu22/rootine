# AI service API

Internal HTTP API called only by the backend; not exposed directly to the browser.

- Base URL inside Docker: `http://ai-service:8000`
- Base URL locally: `http://localhost:8000`

With `AI_MOCK=true` the service runs in **mock mode** and returns fixed responses without loading an ONNX model or calling Open-Meteo. With `AI_MOCK=false` the service loads `models/plant-v1/model.onnx` and **refuses to start** if the file is missing or if the model output count does not match the 38 rows in `labels.csv`.

Download the Demo 2 model (`v0.3.1`, calibrated & field-fine-tuned MobileNetV3-Large) before running live:

```bash
cd ai-service
python scripts/download_model.py --tag v0.3.1
```

## GET /health

Response `200`:

```json
{
  "status": "ok",
  "model_version": "plant-v1",
  "mock": false
}
```

`mock` is `true` when `AI_MOCK=true` and `false` when the ONNX model and live weather rules are active.

## GET /v1/crops

Lists all enabled crops from `ai-service/models/plant-v1/labels.csv` and `crops.json`.

The `v0.3.1` model covers all 38 PlantVillage classes across 14 crops:
- **9 enabled multi-class crops** (both diagnosis and weather risk supported): `apple`, `cherry`, `corn`, `grape`, `peach`, `pepper`, `potato`, `strawberry`, `tomato`.
- **5 guarded single-class crops** (disabled in `crops.json`, omitted from this endpoint, and rejected by `/v1/predict` with `crop_not_supported`): `blueberry`, `orange`, `raspberry`, `soybean`, `squash`.

| Field | Meaning |
|---|---|
| `crop` | Lowercase crop identifier (`apple`, `tomato`, ...) |
| `diagnosis_supported` | `true` if photo diagnosis is enabled for this crop |
| `weather_supported` | `true` if at least one weather rule is enabled for this crop |
| `support_level` | `lab_and_field_tested`, `lab_only`, or `not_supported` |
| `weather_rules` | Active weather rule identifiers (`hutton`, `tomcast`, `mills`, `spotts`, `gubler_thomas`, `foliar_wetness`) |
| `classes` | Disease class names the model can output for this crop, in `labels.csv` order (including `healthy`) |

Response `200` (three of the nine enabled crops shown):

```json
[
  {
    "crop": "apple",
    "diagnosis_supported": true,
    "weather_supported": true,
    "support_level": "lab_only",
    "weather_rules": ["mills"],
    "classes": ["apple_scab", "black_rot", "cedar_apple_rust", "healthy"]
  },
  {
    "crop": "cherry",
    "diagnosis_supported": true,
    "weather_supported": true,
    "support_level": "lab_only",
    "weather_rules": ["gubler_thomas"],
    "classes": ["powdery_mildew", "healthy"]
  },
  {
    "crop": "tomato",
    "diagnosis_supported": true,
    "weather_supported": true,
    "support_level": "lab_only",
    "weather_rules": ["hutton", "tomcast"],
    "classes": [
      "bacterial_spot",
      "early_blight",
      "late_blight",
      "leaf_mold",
      "septoria_leaf_spot",
      "spider_mites two-spotted_spider_mite",
      "target_spot",
      "tomato_yellow_leaf_curl_virus",
      "tomato_mosaic_virus",
      "healthy"
    ]
  }
]
```

## POST /v1/predict

Request: `multipart/form-data`

| Part | Required | Meaning |
|---|---|---|
| `image` | yes | Leaf photo, maximum 10 MB (EXIF orientation applied automatically) |
| `crop` | no | Parcel crop name (case-insensitive, trimmed). When provided, predictions are masked to that crop's classes |

Response `200`:

| Field | Values |
|---|---|
| `status` | `confident`, `unsure`, `invalid_image`, `crop_not_supported` |
| `crop` | Normalized crop used. Without `crop` in the request, the crop of the top unmasked class (`tomato` in mock mode) |
| `crop_check` | `ok`, `mismatch`, or `null` when no inference ran (`invalid_image`, `crop_not_supported`) |
| `top_predictions` | Up to 3 items: `{ "label": "<crop>_<disease>", "disease": "<disease>", "probability": 0..1 }`. Empty list for `invalid_image` or `crop_not_supported` |
| `support_level` | `lab_and_field_tested`, `lab_only`, or `not_supported` |
| `model_version` | Model identifier from `metadata.json` (e.g. `plant-v1`) |

How predictions and flags are computed (`v0.3.1` calibration parameters from `metadata.json`):

- Logits across all 38 classes are temperature-scaled (`temperature = 1.5167`) before softmax.
- With `crop`, softmax is recomputed strictly over that crop's classes so only valid diseases for the parcel crop can win.
- Without `crop`, all 38 classes compete; if a disabled single-class crop wins, `support_level` is `not_supported` and `crop_check` is `ok`.
- `crop_check` is `mismatch` when the requested crop's classes collectively receive less than `crop_match_threshold` (`0.1` in `v0.3.1`, default `0.5` if omitted) of the pre-masking calibrated probability. `mismatch` is a warning for the UI and does not alter `status`.
- `status` is `unsure` when the top prediction probability is below `confidence_threshold` (`0.6` in `v0.3.1`).
- `invalid_image` is returned for unreadable files, uploads larger than 10 MB, or decompression-bomb images.
- `crop_not_supported` is returned before running inference for unknown crops or the 5 guarded single-class crops (`blueberry`, `orange`, `raspberry`, `soybean`, `squash`).

Example — `confident` (`crop=potato`):

```json
{
  "status": "confident",
  "crop": "potato",
  "crop_check": "ok",
  "top_predictions": [
    { "label": "potato_early_blight", "disease": "early_blight", "probability": 0.92 },
    { "label": "potato_late_blight", "disease": "late_blight", "probability": 0.05 },
    { "label": "potato_healthy", "disease": "healthy", "probability": 0.03 }
  ],
  "support_level": "lab_only",
  "model_version": "plant-v1"
}
```

Example — wrong crop warning (`crop_check = "mismatch"`, `crop=apple` on a non-apple leaf):

```json
{
  "status": "confident",
  "crop": "apple",
  "crop_check": "mismatch",
  "top_predictions": [
    { "label": "apple_black_rot", "disease": "black_rot", "probability": 0.6384 },
    { "label": "apple_apple_scab", "disease": "apple_scab", "probability": 0.1516 },
    { "label": "apple_healthy", "disease": "healthy", "probability": 0.1242 }
  ],
  "support_level": "lab_only",
  "model_version": "plant-v1"
}
```

Example — guarded single-class or unknown crop (`crop=blueberry` or `crop=banana`):

```json
{
  "status": "crop_not_supported",
  "crop": "blueberry",
  "crop_check": null,
  "top_predictions": [],
  "support_level": "not_supported",
  "model_version": "plant-v1"
}
```

Example — unreadable upload (`invalid_image`):

```json
{
  "status": "invalid_image",
  "crop": null,
  "crop_check": null,
  "top_predictions": [],
  "support_level": "not_supported",
  "model_version": "plant-v1"
}
```

## POST /v1/risk

Weather-based disease risk for a parcel location and crop. The service fetches 14 days of hourly weather from Open-Meteo (`Europe/Bucharest` timezone: 7 past days + 7 forecast days, or `replay_date - 7d` through `replay_date + 6d` from the Open-Meteo archive API when `replay_date` is set).

Caching and concurrency:
- Responses are cached in memory for `CACHE_TTL` seconds (default `3600` = 1 hour) keyed by `(round(latitude, 2), round(longitude, 2), replay_date | "live")`.
- Concurrent requests sharing the same rounded coordinate key are coalesced via per-key `asyncio.Lock`, preventing redundant Open-Meteo calls during multi-parcel polling.

Active weather rules by enabled crop:

| Crop | Rule(s) | Modelled disease(s) |
|---|---|---|
| `apple` | `mills` | `apple_scab` |
| `cherry` | `gubler_thomas` | `powdery_mildew` |
| `corn` | `foliar_wetness` | `cercospora_leaf_spot_gray_leaf_spot`, `common_rust` |
| `grape` | `spotts` | `black_rot` |
| `peach` | `foliar_wetness` | `bacterial_spot` |
| `pepper` | `foliar_wetness` | `bacterial_spot` |
| `potato` | `hutton` | `late_blight` |
| `strawberry` | `foliar_wetness` | `leaf_scorch` |
| `tomato` | `hutton`, `tomcast` | `late_blight`, `early_blight`, `septoria_leaf_spot` |

Request (JSON):

```json
{
  "latitude": 46.77,
  "longitude": 23.59,
  "crop": "tomato",
  "replay_date": "2026-06-20"
}
```

`replay_date` is optional (`YYYY-MM-DD`). Validation requires `-90 <= latitude <= 90` and `-180 <= longitude <= 180` (otherwise HTTP `422`). Upstream Open-Meteo failures after retries return HTTP `502`.

Response `200`:

| Field | Meaning |
|---|---|
| `crop` | Crop from the request |
| `level` | Overall risk level: `low`, `medium`, `high`, or `not_modelled` |
| `risk_index` | Overall 0–100 display index (maximum across active rules for the crop) |
| `reason` | Concise plain-text explanation summarizing the weather conditions driving the level |
| `diseases` | Per-disease breakdown: `{ "disease", "model", "level", "risk_index" }` |
| `generated_at` | ISO 8601 UTC timestamp |

Example — live `high` risk (`crop=tomato`):

```json
{
  "crop": "tomato",
  "level": "high",
  "risk_index": 85,
  "reason": "High tomato risk — late blight: 2 consecutive days with min temp ≥ 10 °C and ≥ 6h RH ≥ 90%; early blight, septoria leaf spot: cumulative TOMCAST DSV reached 16 across 6 wet days (action threshold ≥ 15).",
  "diseases": [
    { "disease": "early_blight", "model": "tomcast", "level": "high", "risk_index": 77 },
    { "disease": "late_blight", "model": "hutton", "level": "high", "risk_index": 85 },
    { "disease": "septoria_leaf_spot", "model": "tomcast", "level": "high", "risk_index": 77 }
  ],
  "generated_at": "2026-12-10T07:00:00Z"
}
```

Example — live `low` risk (`crop=apple`):

```json
{
  "crop": "apple",
  "level": "low",
  "risk_index": 5,
  "reason": "Low apple risk — apple scab: no sustained leaf-wetness period above infection thresholds.",
  "diseases": [
    { "disease": "apple_scab", "model": "mills", "level": "low", "risk_index": 5 }
  ],
  "generated_at": "2026-12-10T07:00:00Z"
}
```

Example — crop without a weather model (`crop=banana` or `crop=blueberry`):

```json
{
  "crop": "banana",
  "level": "not_modelled",
  "risk_index": 0,
  "reason": "No weather risk model is configured for crop 'banana'.",
  "diseases": [],
  "generated_at": "2026-12-10T07:00:00Z"
}
```

## POST /v1/threat

Placeholder for regional outbreak threat aggregation. Currently returns a fixed mock response:

```json
{
  "level": "low",
  "reason": "Mock response: threat level is not implemented yet."
}
```
