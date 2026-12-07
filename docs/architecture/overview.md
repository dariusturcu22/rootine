# Architecture overview

Rootine has three parts in one repository: `frontend/`, `backend/` and `ai-service/`. `docker-compose.yml` runs them together with a database and a message broker.

## Components

| Component | Technology | Port | Role |
|---|---|---|---|
| `web` | nginx with the built React app | 80 | Serves the app on `/` and forwards `/api/*` to the backend |
| `backend` | Java 21, Spring Boot 4 | 8080 | REST API, auth, parcels, diagnoses, daily risk job, alerts |
| `ai-service` | Python 3.11, FastAPI, ONNX Runtime | 8000 | Image diagnosis and weather-based disease risk |
| `db` | PostgreSQL with PostGIS | 5432 | Users, parcels (geometries), diagnoses, risk results |
| `rabbitmq` | RabbitMQ with management UI | 5672, 15672 | Alert messages between the daily job and the alert consumer |
| `mailpit` | Mailpit | 1025 (SMTP), 8025 (web UI) | Local mail sink for development: alert emails are caught here, not sent out |

## How the parts talk

- The browser only talks to `web`. `/` returns the React app. `/api/*` is forwarded to the backend (nginx removes the `/api` prefix). The live alert stream (SSE) also goes through `/api`; nginx has proxy buffering off for it.
- The AI service is internal. Only the backend calls it: `/v1/predict`, `/v1/risk`, `/v1/crops`.
- The AI service gets weather from Open-Meteo itself (1-hour cache) and computes disease risk with published rule models. There is no ML on weather. The backend has no weather module.
- Uploaded photos are saved on the Docker volume `uploads`. The database stores only the file path.

## Daily risk job and alerts

1. Once a day the backend goes through the parcels of all users. The default time is 06:00 UTC (`RISK_REFRESH_CRON`, `RISK_REFRESH_ZONE`).
2. For each parcel it calls the AI service `POST /v1/risk` with the parcel centre and crop, and stores the latest result (one row per parcel). If the AI call fails, the parcel is skipped and its last good result stays.
3. `GET /risk/heatmap` reads the stored results: one point per parcel of the user. Parcels without a stored result are left out.
4. If the new risk level is `high`, the backend publishes a message to RabbitMQ. Low and medium risk send nothing.
5. A consumer reads the message and sends an email to the parcel owner. If sending fails, RabbitMQ retries up to three times, then moves the message to a dead-letter queue.
6. After the email is sent, the consumer pushes a `risk-alert` SSE event to the owner's open streams (`GET /alerts/stream`). Events are not replayed for a user who was offline.

## What is real today

- Real on `main`: the daily job, stored risk, `GET /risk/heatmap`, the RabbitMQ alert flow, email (to Mailpit in development) and the SSE stream. The backend does not call the AI endpoint `POST /v1/threat`, which is still a fixed mock answer.
- The frontend does not use the heatmap or the SSE stream yet. The map has no heatmap layer and the alerts page shows "Stream not connected".
- Weather rules: Hutton and TOMCAST (tomato, potato), Mills (apple), Spotts (grape). Other crops return `not_modelled`.
- Diagnosis: the classifier on `main` serves the 13 tomato and potato classes. Other crops are listed by `GET /v1/crops`, but a photo diagnosis for them returns `crop_not_supported` until the 38-class model is served (open pull request #129).

## Diagnosis flow

1. The farmer uploads a leaf photo for a parcel.
2. The backend saves the file, then calls the AI service `POST /v1/predict` with the image and the parcel's crop.
3. The AI service returns the top 3 predictions and a status. The backend stores the result and returns it.

## Diagram

```mermaid
flowchart LR
    Browser -->|"/ and /api/*"| Web["web (nginx, :80)"]
    Web -->|"/api/* (prefix removed)"| Backend["backend (Spring Boot, :8080)"]
    Backend --> DB[("db (PostGIS, :5432)")]
    Backend -->|"/v1/predict, /v1/risk, /v1/crops"| AI["ai-service (FastAPI, :8000)"]
    Backend -->|"high risk message"| MQ[["rabbitmq (:5672)"]]
    MQ -->|consumer| Backend
    Backend -->|email| SMTP[Mail server]
    Backend -.->|SSE events| Browser
    AI -->|weather, 1 h cache| Meteo[Open-Meteo]
    Backend --- Uploads[("uploads volume")]
```

## Models

One image model (MobileNetV3-Large) serves all crops. The crop of the parcel is used as a mask over the classes. The classes are read from `ai-service/models/plant-v1/labels.csv`, never hardcoded. Model files are not in Git; see [ADR 0008](../decisions/0008-models-in-github-releases.md).
