# Sprint 3

- **Dates:** 2026-11-19 - 2026-12-02
- **Goal:** Backend risk and alert flow, a 38-class model, and training with background augmentation. The status below is from 1 December 2026.

## Planned

| Issue | Team | Status |
|---|---|---|
| #93 (ML-13): train the 38-class model | AI | Done (PR #104) |
| #96 (ML-16): Spotts rule for grape black rot | AI | Done (PR #103) |
| #109 (ML-17): background augmentation for training | AI | Done (PR #119) |
| #113: field-augmented 38-class model | AI | PR #122 open |
| #94 (ML-14): serve all 38 classes | AI | PR #129 open |
| #112 (ML-20): more weather rules | AI | PR #128 open |
| #110, #111 (ML-18, ML-19): field test set and field evaluation | AI | Open |
| #105 (BE-1): register, login, `GET /me` | Backend | Done (PR #106). The issue is still open |
| #107 (BE-2): store and refresh risk per parcel | Backend | Done (PR #108) |
| #120 (BE-03): risk heatmap | Backend | Done (PR #123) |
| #121 (BE-04): high-risk alerts | Backend | Done (PR #126) |
| #98 to #101 (FE-14 to FE-17): login, heatmap, alerts page, 38 crops | Frontend | Open. PRs #118 and #127 are in review |

## Done

- **38-class model (PR #104, 19 Nov):** `mobilenet_v3_large` trained on all 38 PlantVillage classes and exported to ONNX. Test accuracy 0.9973 and macro F1 0.9960 on 8,184 test images (`ai-service/models/plant-v1/outputs_38c/metrics.json`). The model file is attached to the published release `v0.2.0-demo2` (1 Dec).
- **Spotts rule (PR #103, 23 Nov):** grape black rot, with an 85 % humidity threshold passed to the daily summary.
- **Background augmentation (PR #119, 30 Nov):** `training/augmentations.py` puts leaves on soil, foliage, sky and wood backgrounds, and `train.py` has `--field-aug`.
- **Auth (PR #106, 21 Nov):** `POST /auth/register`, `POST /auth/login` and `GET /me`.
- **Stored risk and daily job (PR #108, 21 Nov):** Flyway migration `V5`, one latest risk row per parcel, and a scheduled refresh (06:00 UTC by default). A failed AI call skips the parcel and keeps its last result.
- **Heatmap (PR #123, 28 Nov):** `GET /risk/heatmap` returns one point per owned parcel with a stored result.
- **High-risk alerts (PR #126, 28 Nov):** a RabbitMQ queue with a dead-letter queue, an email consumer (Mailpit in `docker-compose.yml` for development) and the `GET /alerts/stream` SSE stream.

## Not done and why

- **Serving the 38-class model:** PR #129 is open. Until it merges, the AI service on `main` serves only tomato and potato.
- **Field-augmented model:** PR #122 is open. Its model is in the draft release `v0.3.0`, which is not published.
- **More weather rules:** PR #128 is open.
- **Frontend:** the heatmap layer (#99) and the live alerts page (#100) are not built. The alerts page still shows "Stream not connected". PRs #118 (login and registration) and #127 (all crops in the diagnosis form) wait for review.
- **Field test set and field evaluation** (#110, #111): not on `main`.
- **Release `v0.1.0-demo1`** is still a draft, but `ai-service/models/plant-v1/metadata.json` and the download script on `main` still point to it. PR #129 changes them to `v0.2.0-demo2`.

## Retrospective

- **What went well:**
  - The backend risk flow (PRs #108, #123, #126) was built in small steps, each with tests.
  - The 38-class model reaches 0.9973 accuracy on the PlantVillage test split.
- **What to improve:**
  - Five PRs (#118, #122, #127, #128, #129) were open and waiting for review on 1 December, 11 days before Demo 2.
  - The frontend is behind the backend: the heatmap and the alerts stream exist in the API but not in the app.
  - The draft releases (`v0.1.0-demo1`, `v0.3.0`) should be published or removed, so the download script and the docs never point to a draft.
  - PRs #81 and #84 are old and still open.
  - Lab accuracy is not field accuracy. The field test set (#110) must exist before we claim anything about real photos.
  - PRs should carry `Closes #<issue>`, so issues such as #105 close when the work merges.
- **Actions for the next sprint:**
  - Review and merge #129, #128, #127 and #118 first.
  - Build the heatmap layer and connect the alerts page to the SSE stream.
  - Prepare the Demo 2 presentation (12 December 2026).
