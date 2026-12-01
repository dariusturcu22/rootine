# Rootine

Rootine helps farmers find plant diseases early. Farmers draw their parcels on a map, upload photos of leaves and get a diagnosis from an ML model. They also see a map of weather-based disease risk and get alerts when the risk is high.

## The problem

Plant diseases are easy to miss at the start and expensive to fix late. Farmers need a quick way to check a leaf, and an early warning when the weather makes a disease likely on their land.

## Main features

- Draw and manage parcels on a map.
- Upload a leaf photo and get a diagnosis (top 3 predictions).
- Weather-based disease risk map (heatmap) for all parcels.
- Alerts by email and live in the app when the risk is high.
- All crops in the long run. The model is trained on all 38 PlantVillage classes (9 crops with more than one class). See [Status and dates](#status-and-dates) for what `main` serves today.

## Architecture

```mermaid
flowchart LR
    Browser -->|"/ and /api/*"| Web["web: nginx + React"]
    Web -->|"/api/*"| Backend["backend: Spring Boot"]
    Backend --> DB[("PostgreSQL + PostGIS")]
    Backend -->|"/v1/predict, /v1/risk"| AI["ai-service: FastAPI + ONNX Runtime"]
    Backend -->|"high risk"| MQ[["RabbitMQ"]]
    MQ -->|consumer| Backend
    Backend -->|"alert email"| Mail["Mail server (Mailpit in development)"]
    Backend -.->|"SSE alerts"| Browser
    AI -->|weather| Meteo[Open-Meteo]
```

More details: [docs/architecture/overview.md](docs/architecture/overview.md).

## Tech stack

| Part | Stack |
|---|---|
| Frontend | React, TypeScript, Vite, TanStack Query, Zustand, Leaflet, Vitest |
| Backend | Java 21, Spring Boot 4, PostgreSQL with PostGIS, Flyway, RabbitMQ, JWT |
| AI | Python 3.11, FastAPI, ONNX Runtime (MobileNetV3-Large), Open-Meteo, pytest |
| Infra | Docker Compose, nginx, GitHub Actions |

## Team

Team **Work in Progress (WIP)**, 8 people.

| Part | Member | GitHub | Role |
|---|---|---|---|
| Frontend | Beatrice C. | [@BeatriceChirila](https://github.com/BeatriceChirila) | Scrum Master, representative |
| Frontend | Ariana C. | [@CioataAriana](https://github.com/CioataAriana) | Scrum Master, representative |
| Backend | Alex V. | [@Alecs06](https://github.com/Alecs06) | Scrum Master, representative |
| Backend | Alex U. | [@AlexU05](https://github.com/AlexU05) | |
| Backend | Violeta U. | [@VioletaUngureanu](https://github.com/VioletaUngureanu) | |
| AI | Darius T. | [@DariusTurcu22](https://github.com/DariusTurcu22) | Team lead, representative |
| AI | Maia Ț. | [@tapordeimaia](https://github.com/tapordeimaia) | Scrum Master |
| AI | Andreea Z. | [@deea-andreea](https://github.com/deea-andreea) | |

## Course

Proiect Colectiv, Babeș-Bolyai University (UBB), Faculty of Mathematics and Computer Science, 2026-27.

## Status and dates

State of `main` on 1 December 2026:

- **Backend:** register, login and `GET /me`; parcels (list, create, replace, delete); photo diagnosis upload; crop list; live risk for one parcel; a daily job (06:00 UTC by default) that stores the latest risk of every parcel; `GET /risk/heatmap`; high-risk alerts through RabbitMQ, email and an SSE stream (`GET /alerts/stream`). `GET /parcels/{id}` still returns 501.
- **AI service:** photo diagnosis and weather risk. The classifier on `main` serves the 13 tomato and potato classes. Weather rules exist for tomato and potato (Hutton, TOMCAST), apple (Mills) and grape (Spotts). Other crops get `not_modelled`.
- **Frontend:** login, parcels on the map, leaf diagnosis, and a risk view per parcel. The heatmap on the map and the live alerts page are not connected to the backend yet.
- **Not on `main` yet:** serving all 38 classes (open pull request #129), more weather rules (#128), the new login and registration page (#118), the crop list for all crops in the diagnosis form (#127).

Demo 1 was planned for 13 November 2026. Demo 2 is on Saturday 12 December 2026.

| Date | Milestone |
|---|---|
| Wed 4 Nov 2026 | Mentor meeting |
| Fri 13 Nov 2026 | Demo 1 |
| Sat 12 Dec 2026 | Demo 2 |
| 16-17 Jan 2027 | Final evaluation |

## Links

- [SETUP.md](SETUP.md): how to install and run everything
- [CONTRIBUTING.md](CONTRIBUTING.md): how we work (branches, commits, PRs)
- [docs/](docs/README.md): architecture, decisions, API contract, sprints, meetings
