# Backend Sprint 2

- **Dates:** 2026-11-18 - 2026-11-21
- **Demo 2:** 2026-12-12
- **Goal:** Replace demo-only backend behavior with email authentication, weather risk for every parcel, and the first working email alert flow.
- **Owners:** TBD
- **Ticket IDs:** Proposed backend IDs; map them to GitHub issues when the tickets are created.

## Current backend status

- `POST /auth/register`, `POST /auth/login`, and `GET /me` are documented but return `501`. The user table, request DTOs, JWT encoder/decoder, and optional local demo-token flow already exist.
- `GET /parcels/{id}/risk` calls the AI service for one owned parcel. There is no stored risk result or scheduled risk refresh. `GET /risk/heatmap` returns `501`.
- The mail and RabbitMQ connection settings and alert event DTO exist. There is no risk publisher, email consumer, or working `/alerts/stream`; the stream returns `501`.
- `GET /crops` already passes the AI service crop list through. It should not hardcode the crop catalog.

## Planned tickets

| Ticket | Title | Effort | Deadline | Depends on |
|---|---|---:|---|---|
| BE-01 | Implement email registration, login, and current-user lookup | 4 h | Thu, Nov 19, 20:00 | None |
| BE-02 | Store and refresh weather risk for every parcel | 6 h | Fri, Nov 20, 18:00 | AI `/v1/risk` contract |
| BE-03 | Return every user's latest parcel risk in the heatmap | 2 h | Fri, Nov 20, 21:00 | BE-02 |
| BE-04 | Deliver high-risk alerts by email and live event | 5 h | Sat, Nov 21, 18:00 | BE-01, BE-02 |
| BE-05 | Update API documentation and verify the Demo 2 backend flow | 2 h | Sat, Nov 21, 21:00 | BE-01 to BE-04 |

### BE-01 Implement email registration, login, and current-user lookup

Implement `POST /auth/register`, `POST /auth/login`, and `GET /me` using the existing user entity, DTOs, repository, and JWT configuration.

- Hash passwords with the configured password encoder; never store or log plaintext passwords.
- Normalize email addresses consistently and enforce uniqueness, including concurrent registrations.
- Issue the documented one-hour JWT on successful login. Return the same friendly authentication error for an unknown email and a wrong password.
- Keep `/auth/demo-token` available only when `DEMO_TOKEN_ENABLED=true`; it is not the normal login flow.
- Add unit and integration tests for registration, duplicate emails, invalid input, successful login, incorrect credentials, token expiry/claims, and `GET /me`.

**Definition of done:** The documented auth endpoints work with persisted accounts and JWTs; tests confirm passwords are hashed and protected endpoints reject missing or invalid tokens.

### BE-02 Store and refresh weather risk for every parcel

Add a Flyway migration and persistence model for the latest risk result per parcel. Implement the scheduled refresh described by the backend architecture: load parcels across all users, call the AI service with each parcel's centre and crop, and save the returned overall and disease risks, explanation, and timestamp.

- Keep weather-rule calculations in the AI service; do not add a backend weather module.
- Process parcels independently. A failed AI request must be logged and must not stop later parcels or replace that parcel's last good result.
- Configure the refresh schedule through application configuration rather than embedding a schedule in business logic.
- Cover multiple users, all supported crops, unsupported/not-modelled results, and per-parcel AI failures in tests.

**Definition of done:** A refresh stores the latest AI response for every successfully processed parcel, and a failure for one parcel does not block the rest.

### BE-03 Return every user's latest parcel risk in the heatmap

Replace the `501` implementation of `GET /risk/heatmap` with one point per parcel owned by the authenticated user, using the parcel centre and latest stored risk result.

- Do not return another user's parcels or risk data.
- Return an empty list when the user has no parcels.
- Define and document how parcels without a successful risk result appear; do not silently substitute a fabricated risk.
- Add controller and integration tests for multiple parcels, ownership isolation, empty results, and latest-result selection.

**Definition of done:** The authenticated heatmap reads stored results for all of the user's parcels and matches the existing response contract.

### BE-04 Deliver high-risk alerts by email and live event

Complete the alert flow in line with [ADR 0005](../decisions/0005-alerts-rabbitmq-email-sse.md): publish a message when a parcel's risk is high, then use a RabbitMQ consumer to send an email to the parcel owner's registered address and publish the existing `risk-alert` SSE event.

- Include the parcel name, crop, risk level/index, explanation, and generation time in the message.
- Do not send alerts for low or medium risk.
- Configure and verify a local SMTP sink or test mail server; the current Compose stack has RabbitMQ but no mail service.
- Test that failures are visible and retried according to the queue configuration, and that a mail failure does not interrupt risk evaluation.
- Keep the documented SSE authentication approach; do not put JWTs in stream URLs.

**Definition of done:** A high-risk result for one user's parcel produces an email to that user and the documented live event; non-high results do not produce alerts.

### BE-05 Update API documentation and verify the Demo 2 backend flow

Update [the backend API contract](../api/backend.md) to describe the implemented behavior and the expanded AI crop catalog. Check the current AI-service implementation before documenting the nine supported crops and new weather rules.

- Verify `/crops` passes through the AI service's current enabled crops rather than a backend-maintained list.
- Run the backend test suite and a configured end-to-end flow: register, log in, create parcels, refresh/read their risks, and observe a high-risk email/event.
- Record any AI-service integration blocker clearly; use the documented AI contract for isolated backend tests rather than making backend completion depend on an unavailable model artifact.

**Definition of done:** API documentation matches the implementation, the required backend tests pass, and the registration-to-risk-alert flow is demonstrated end to end.

## Dependencies and scope

- AI tickets ML-12 to ML-16 provide the expanded crop catalog and weather rules. Backend risk code consumes their `/v1/risk` results; it must not duplicate those rules. Confirm that the AI changes are available before cross-service verification.
- Model training and 38-class inference affect diagnosis, not the backend's weather-risk calculations.
- Durable alert history is not included in this sprint: the current alert contract is a live SSE stream plus email. If the frontend alert page must show past alerts, create and agree a separate history API ticket before adding that contract.
- Password reset, email verification, refresh tokens, and changing existing endpoint request/response shapes are out of scope.

## Sprint completion checklist

- [ ] BE-01 to BE-05 complete and reviewed.
- [ ] New persistence changes use an additive Flyway migration.
- [ ] Tests cover the new behavior; API contract documentation is updated.
- [ ] Backend verification passes using the commands in [SETUP.md](../../SETUP.md#backend).
- [ ] Local email delivery and the RabbitMQ alert flow are demonstrated with the Compose stack and configured SMTP service.
