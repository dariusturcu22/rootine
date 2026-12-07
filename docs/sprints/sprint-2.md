# Sprint 2

- **Dates:** 2026-11-14 - 2026-11-18
- **Goal:** Widen the AI service beyond tomato and potato: more weather rules and all multi-class crops enabled in the crop list.

## Planned

| Issue | Team | Status |
|---|---|---|
| #95 (ML-15): Mills rule for apple scab | AI | Done (PR #97) |
| #92 (ML-12): enable all multi-class crops in `crops.json` | AI | Done (PR #102) |
| #96 (ML-16): Spotts rule for grape black rot | AI | Not merged in this sprint (PR #103, merged 23 Nov) |
| #93 (ML-13): train the 38-class model | AI | Not merged in this sprint (PR #104, merged 19 Nov) |

## Done

- **Mills rule (PR #97, merged 16 Nov):** `ai-service/app/weather/rules/mills.py` assesses apple scab from wet hours and mean temperature. It is registered in `registry.py` and linked to `apple_scab` in `labels.csv` and `crops.json`. `/v1/risk` now evaluates any crop that has weather rules.
- **All multi-class crops enabled (PR #102, merged 17 Nov):** `crops.json` enables apple, cherry, corn, grape, peach, pepper, potato, strawberry and tomato. The five single-class crops stay disabled. `test_crops.py` covers both groups.

## Not done and why

- The Spotts rule (PR #103) and the 38-class training (PR #104) were still in review at the end of the sprint. Both merged in Sprint 3.
- Pull request #81 (presentation deck) and pull request #84 (backend Demo 1 fixes) were opened on 11 Nov and are still open.

## Retrospective

- **What went well:**
  - Weather rules are small separate modules behind one registry, so a new rule needs a new file and one registry line.
  - Every merged PR changed its tests (`test_weather_rules.py`, `test_crops.py`).
- **What to improve:**
  - Enabling all crops in `crops.json` (PR #102) was merged while the classifier on `main` still serves only the 13 tomato and potato classes. `GET /v1/crops` lists nine crops, but diagnosis for seven of them returns `crop_not_supported`. The open PR #129 fixes this.
  - Issues #85 to #91 were closed on 17 Nov and replaced by new issues (#92 to #96). Keep one issue per task so the board shows the real status.
  - PRs #81 and #84 are old and still open. Close or merge them.
- **Actions for the next sprint:**
  - Serve the 38-class model (issue #94).
  - Review PRs within one working day.
