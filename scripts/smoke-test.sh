#!/usr/bin/env bash
set -euo pipefail

readonly api_base_url="${SMOKE_API_BASE_URL:-http://localhost/api}"
readonly ai_base_url="${SMOKE_AI_BASE_URL:-http://localhost:8000}"
readonly ai_only="${SMOKE_AI_ONLY:-false}"
readonly status_ok=200
readonly status_created=201
readonly tiny_png_base64="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
readonly enabled_crops=(apple cherry corn grape peach pepper potato strawberry tomato)
readonly guarded_crops=(blueberry orange raspberry soybean squash)

work_directory="$(mktemp -d)"
trap 'rm -rf "$work_directory"' EXIT
readonly response_body_file="$work_directory/response.json"
readonly leaf_image_file="$work_directory/leaf.png"
readonly invalid_image_file="$work_directory/invalid.txt"

fail() {
  echo "Smoke test failed: $1" >&2
  if [ -s "$response_body_file" ]; then
    echo "Last response body:" >&2
    cat "$response_body_file" >&2
    echo >&2
  fi
  exit 1
}

expect_status() {
  local step_name="$1" expected_status="$2" actual_status="$3"
  if [ "$actual_status" != "$expected_status" ]; then
    fail "$step_name returned HTTP $actual_status, expected $expected_status"
  fi
  echo "$step_name: HTTP $actual_status" >&2
}

prepare_sample_files() {
  echo "$tiny_png_base64" | base64 -d > "$leaf_image_file"
  printf 'not-a-valid-image' > "$invalid_image_file"
}

check_ai_health() {
  local http_status
  http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' "$ai_base_url/health")
  expect_status "GET $ai_base_url/health" "$status_ok" "$http_status"
  jq -e '.status == "ok" and (.model_version | length > 0) and (.mock | type == "boolean")' "$response_body_file" > /dev/null \
    || fail "unexpected /health payload"
  jq -r '.mock' "$response_body_file"
}

check_ai_crops() {
  local http_status crop
  http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' "$ai_base_url/v1/crops")
  expect_status "GET $ai_base_url/v1/crops" "$status_ok" "$http_status"
  jq -e 'length == 9 and all(.[]; .diagnosis_supported == true and .weather_supported == true and (.weather_rules | length >= 1))' "$response_body_file" > /dev/null \
    || fail "expected 9 enabled crops with diagnosis and weather support"
  for crop in "${enabled_crops[@]}"; do
    jq -e --arg crop "$crop" 'any(.[]; .crop == $crop)' "$response_body_file" > /dev/null \
      || fail "enabled crop '$crop' missing from /v1/crops"
  done
  for crop in "${guarded_crops[@]}"; do
    jq -e --arg crop "$crop" 'all(.[]; .crop != $crop)' "$response_body_file" > /dev/null \
      || fail "guarded single-class crop '$crop' must not be listed in /v1/crops"
  done
}

check_ai_predict() {
  local ai_mock="$1" http_status crop
  http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$ai_base_url/v1/predict" \
    -F "image=@$leaf_image_file;type=image/png" \
    -F "crop=tomato")
  expect_status "POST $ai_base_url/v1/predict (tomato)" "$status_ok" "$http_status"
  jq -e '.crop == "tomato" and (.status == "confident" or .status == "unsure") and (.top_predictions | length >= 1)' "$response_body_file" > /dev/null \
    || fail "unexpected /v1/predict response for tomato"

  for crop in blueberry banana; do
    http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$ai_base_url/v1/predict" \
      -F "image=@$leaf_image_file;type=image/png" \
      -F "crop=$crop")
    expect_status "POST $ai_base_url/v1/predict ($crop)" "$status_ok" "$http_status"
    jq -e --arg crop "$crop" '.status == "crop_not_supported" and .crop == $crop and .crop_check == null and (.top_predictions | length == 0)' "$response_body_file" > /dev/null \
      || fail "expected crop_not_supported for '$crop'"
  done

  http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$ai_base_url/v1/predict" \
    -F "image=@$invalid_image_file;type=text/plain")
  expect_status "POST $ai_base_url/v1/predict (invalid image)" "$status_ok" "$http_status"
  jq -e '.status == "invalid_image" and .crop_check == null and (.top_predictions | length == 0)' "$response_body_file" > /dev/null \
    || fail "expected invalid_image for non-image upload"

  local sample_photo="${SMOKE_SAMPLE_IMAGE:-.claude/skills/rootine-presentations/template/assets/example-diagnosis.jpg}"
  if [ "$ai_mock" = "false" ] && [ -f "$sample_photo" ]; then
    http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$ai_base_url/v1/predict" \
      -F "image=@$sample_photo;type=image/jpeg" \
      -F "crop=apple")
    expect_status "POST $ai_base_url/v1/predict (mismatch check)" "$status_ok" "$http_status"
    jq -e '.crop == "apple" and .crop_check == "mismatch"' "$response_body_file" > /dev/null \
      || fail "expected crop_check=mismatch for wrong crop on sample photo"
  fi
}

check_ai_risk() {
  local http_status crop
  for crop in "${enabled_crops[@]}"; do
    http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$ai_base_url/v1/risk" \
      -H 'Content-Type: application/json' \
      -d "{\"latitude\":46.77,\"longitude\":23.59,\"crop\":\"$crop\"}")
    expect_status "POST $ai_base_url/v1/risk ($crop)" "$status_ok" "$http_status"
    jq -e --arg crop "$crop" '.crop == $crop and (.level == "low" or .level == "medium" or .level == "high") and (.reason | length > 0) and (.diseases | length >= 1)' "$response_body_file" > /dev/null \
      || fail "unexpected /v1/risk response for '$crop'"
  done

  http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$ai_base_url/v1/risk" \
    -H 'Content-Type: application/json' \
    -d '{"latitude":46.77,"longitude":23.59,"crop":"banana"}')
  expect_status "POST $ai_base_url/v1/risk (banana)" "$status_ok" "$http_status"
  jq -e '.crop == "banana" and .level == "not_modelled" and .risk_index == 0 and (.diseases | length == 0)' "$response_body_file" > /dev/null \
    || fail "expected not_modelled /v1/risk response for banana"
}

request_demo_token() {
  local http_status
  http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$api_base_url/auth/demo-token")
  expect_status "POST /auth/demo-token" "$status_ok" "$http_status"
  jq -er '.accessToken' "$response_body_file" || fail "demo token response has no accessToken"
}

create_parcel() {
  local access_token="$1" http_status
  http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$api_base_url/parcels" \
    -H "Authorization: Bearer $access_token" \
    -H 'Content-Type: application/json' \
    -d '{"name":"Smoke test field","crop":"tomato","geometry":{"type":"Polygon","coordinates":[[[23.59,46.77],[23.60,46.77],[23.60,46.78],[23.59,46.78],[23.59,46.77]]]}}')
  expect_status "POST /parcels" "$status_created" "$http_status"
  jq -er '.id' "$response_body_file" || fail "parcel response has no id"
}

upload_diagnosis() {
  local access_token="$1" parcel_id="$2" http_status
  http_status=$(curl -sS -o "$response_body_file" -w '%{http_code}' -X POST "$api_base_url/diagnoses" \
    -H "Authorization: Bearer $access_token" \
    -F "image=@$leaf_image_file;type=image/png" \
    -F "parcelId=$parcel_id")
  expect_status "POST /diagnoses" "$status_created" "$http_status"
  local diagnosis_status
  diagnosis_status=$(jq -er '.status' "$response_body_file") || fail "diagnosis response has no status"
  echo "Diagnosis status: $diagnosis_status"
}

main() {
  local ai_mock access_token parcel_id
  prepare_sample_files

  ai_mock=$(check_ai_health)
  check_ai_crops
  check_ai_predict "$ai_mock"
  check_ai_risk

  if [ "$ai_only" != "true" ]; then
    access_token=$(request_demo_token)
    parcel_id=$(create_parcel "$access_token")
    echo "Created parcel $parcel_id"
    upload_diagnosis "$access_token" "$parcel_id"
  fi
  echo "Smoke test passed."
}

main "$@"
