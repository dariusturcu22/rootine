# Backend Team - Sprints 5 & 6

- **Dates:** 2026-12-14 - 2027-01-15
- **Final demo:** 2027-01-16 or 2027-01-17 (to be confirmed)
- **Code freeze:** 2027-01-11 at 20:00
- **Goal:** Complete the backend contracts and features needed for the final demo, secure the deployed API, and verify the full application flow.
- **Owners:** To be assigned by the backend team.
- **Ticket IDs:** Proposed backend IDs; map them to GitHub issues when the tickets are created.
- **Planning note:** Effort and dates below are initial estimates. Confirm capacity and owners with the team before creating issues.

## Team constraints and dependencies

- From **2026-12-21 to 2027-01-03**, plan for only 2-3 hours per person per week. Keep work small and independent during this period.
- Agree API contracts with Frontend and AI before implementation. Update `docs/api/` in the same PR as every contract change.
- Frontend needs contracts for profile and authentication, parcel details and risk history, persistent alerts, subscriptions, and diagnosis explanations.
- AI owns disease-risk and image-explanation calculations. The backend should call the AI service and pass through its documented results; it must not duplicate those calculations.
- Subscription prices, plan limits, and expired or failed payment behavior are still product decisions. Agree these with Frontend before implementing enforcement.
- **Email provider proposal:** Use Resend's free tier for live transactional email (password resets and risk alerts), while keeping Mailpit for local development. The proposed free limits are 3,000 emails/month and 100/day; confirm current limits and suitability before deployment. [Resend SMTP setup](https://resend.com/docs/send-with-smtp) requires an API key and a verified sending domain. This is a proposal, not a production commitment.

## Calendar

| Period | Focus |
|---|---|
| 2026-12-14 - 2026-12-18 | Agree cross-team API contracts and deploy proposal; confirm ticket owners, estimates, and scope. |
| 2026-12-21 - 2027-01-03 | Reduced holiday capacity. Work only on agreed, isolated tasks that fit the 2-3 hour weekly budget. |
| 2027-01-04 - 2027-01-11 | Complete essential features and integration tests. No new features after code freeze on Jan 11 at 20:00. |
| 2027-01-12 - 2027-01-15 | Fixes, API documentation, clean-install and deployment checks, and demo rehearsal. |
| 2027-01-16 or 2027-01-17 | Final demo. |

## Proposed essential tickets

| Ticket | Title | Initial effort | Target | Depends on |
|---|---|---:|---|---|
| BE-06 | Agree API contracts and deployment requirements | 2 h | Dec 18 | Frontend and AI representatives |
| BE-07 | Complete parcel detail and risk history | 4 h | Jan 5 | BE-06 |
| BE-08 | Add profile and account settings | 4 h | Jan 6 | BE-06 |
| BE-09 | Add secure session renewal and password reset | 5 h | Jan 7 | BE-06, mail provider |
| BE-10 | Persist alerts and support read/unread state | 4 h | Jan 8 | BE-06, BE-08 |
| BE-11 | Add simulated subscriptions and enforce agreed limits | 4 h | Jan 8 | BE-06, product decisions |
| BE-12 | Connect diagnosis explanations and recommendations | 3 h | Jan 8 | AI API contract and implementation |
| BE-13 | Validate API input and harden the production deployment | 4 h | Jan 11 | Deploy target selected |
| BE-14 | Run final integration and clean-install rehearsal | 3 h | Jan 15 | BE-07 to BE-13 |

### BE-06 - Agree API contracts and deployment requirements

- Confirm request and response shapes, error cases, authorization, and ownership rules for profile/settings, refresh and password reset, parcel risk history, persistent alerts, subscriptions, and diagnosis explanations.
- Confirm the on-demand diagnosis heatmap input, image response format, ownership/error behavior, and the shape and source of "What to do" recommendations with the AI team.
- Coordinate profile/photo, refresh-cookie, seven-day risk history, persistent alerts/SSE, subscription, and diagnosis-result behavior with the Frontend team.
- Update `docs/api/backend.md` and `docs/api/ai-service.md` where applicable before implementation starts.
- Compare deployment options by location, cost, update process, and machine requirements. Confirm the selected target with the other teams and document what the backend needs from that environment.
- Review the Resend free-tier proposal for both password-reset and risk-alert email, verify its current daily/monthly limits, and confirm a verified sending domain is available.

**Definition of done:** The affected API contracts are reviewed by Backend, Frontend, and AI as applicable; deployment requirements and an owner are recorded.

### BE-07 - Complete parcel detail and risk history

- Implement `GET /parcels/{id}` with the same ownership isolation as the other parcel endpoints.
- Add additive Flyway persistence for risk history, keeping the existing latest-risk behavior for the heatmap.
- Provide the agreed seven-day risk history for one owned parcel. Reuse the existing diagnosis-list contract where it meets the detail-page needs.
- Keep the existing parcel deletion behavior and verify that deletion removes dependent parcel data according to the agreed retention behavior.

**Definition of done:** Parcel detail and risk history return only the authenticated user's data; empty and missing-result cases are documented and tested.

### BE-08 - Add profile and account settings

- Add the agreed display-name and profile-photo fields, with the same content-based image validation and storage protections used for diagnosis uploads.
- Add the email-alert preference. Password change and session invalidation are part of BE-09.
- Protect every operation with authentication and ownership checks. Do not expose upload paths or other users' profile data.

**Definition of done:** Profile changes are persisted, validated, tested, and documented; users can only change their own settings.

### BE-09 - Add secure session renewal and password reset

- Implement the agreed refresh-token flow using a `Secure`, `HttpOnly`, appropriately `SameSite` cookie in deployed environments. Do not put refresh tokens in browser storage or URLs.
- Add password-reset email with a single-use, expiring token. Use the same response whether or not an email address is registered.
- Add password change and invalidate existing sessions according to the agreed token design.
- Rate-limit login, registration, refresh, and password-reset requests.
- Use Resend over SMTP in deployment if the provider proposal is approved; keep Mailpit for local development and tests. Configure the API key and sender address through environment variables, never Git.
- Use STARTTLS on port 587 (or the provider's configured TLS option) and verify delivery for both password-reset and risk-alert messages.

**Definition of done:** Refresh and reset flows pass integration tests for valid, expired, reused, and invalid tokens; authentication responses do not reveal whether an account exists.

### BE-10 - Persist alerts and support read/unread state

- Store alerts so a user can retrieve them after disconnecting from the live stream.
- Add the agreed list and mark-as-read operations; return only alerts belonging to the authenticated user.
- Keep the existing RabbitMQ-based delivery flow. Make alert creation safe against duplicate delivery where the message or job can be retried.
- Continue to deliver the existing SSE event and email, while respecting the user's email-alert preference.

**Definition of done:** A high-risk result is available in alert history and over SSE; read state and ownership are tested, and email preference is respected.

### BE-11 - Add simulated subscriptions and enforce agreed limits

- Agree plan names, limits, trial behavior, and states with Frontend before implementation. The current monetization document leaves these decisions open.
- Implement simulated monthly/yearly selection and the agreed active, expired, and failed states. Do not collect real card data or integrate a payment provider for this demo.
- Enforce agreed limits in backend services, not only in the frontend.

**Definition of done:** Subscription state and limits are returned through the documented API and are enforced by the backend; transitions and boundary cases are tested.

### BE-12 - Connect diagnosis explanations and recommendations

- Implement the backend integration only after the AI team confirms the on-demand heatmap and recommendation contracts.
- Ensure the requested explanation belongs to a diagnosis and parcel owned by the authenticated user.
- Pass through documented recommendations and explanation output without moving model calculations into the backend.
- Map AI-service failures to the documented friendly API error response.

**Definition of done:** An authorized user can retrieve the agreed explanation and recommendations for their diagnosis; invalid ownership, unsupported results, and AI failures are tested.

### BE-13 - Validate API input and harden the production deployment

- Apply agreed length and format limits to new and existing request fields, including parcel names, crop values, polygon point counts and area, and uploaded files. Validate file content, not only its declared MIME type.
- Use friendly Problem Details responses without internal implementation details. Test authorization and ownership for every new endpoint.
- Expose only the public web entry point over HTTP/HTTPS as required by the selected host. Keep PostgreSQL, RabbitMQ management, Mailpit, backend internals, and the AI service private.
- Disable or protect Swagger and OpenAPI endpoints in the deployed environment. Keep demo-token access disabled.
- Coordinate with Frontend on nginx security headers (CSP, HSTS, and `X-Content-Type-Options`) and scan dependencies for known vulnerabilities before release.
- Verify environment-based secrets, HTTPS cookie settings, live SMTP delivery, health checks, accessible logs, and a documented database-backup and restore procedure.
- If Resend is approved, verify the sender domain and DNS records, test both email use cases, and document the free-tier 100/day and 3,000/month limits and what happens if sending is throttled or the quota is reached.
- Measure backend and AI integration latency on the selected deployment target and record any blocker.

**Definition of done:** The deployed API has no demo credentials or public internal service ports, uses configured secrets and SMTP, and passes documented health and backup checks.

### BE-14 - Run final integration and clean-install rehearsal

- Run the documented backend verification commands from [SETUP.md](../../SETUP.md#backend).
- Extend and run the CI end-to-end flow for account, parcel, diagnosis, and simulated subscription behavior. Verify refresh, seven-day risk history, on-demand diagnosis heatmap, alert history/SSE/email, and profile settings against the agreed contracts.
- Prepare repeatable, realistic demo data for a user with parcels in Romania.
- Repeat the setup from a clean installation without manual database changes. Update API documentation and setup/deployment instructions to match the verified behavior.

**Definition of done:** Backend tests pass, API documentation matches the implementation, the clean-install flow is repeatable, and any remaining cross-team blocker is recorded before the demo.

## Stretch work - only if all essential work is on track

### BE-15 - Add account deletion

Implement account deletion only after agreeing what happens to parcel, diagnosis, photo, alert, and subscription data. Document the behavior and test it before enabling the endpoint.

## Sprint completion checklist

- [ ] BE-06 to BE-14 are complete, reviewed, and linked to GitHub issues.
- [ ] Every API contract change is reflected in `docs/api/` in the same PR.
- [ ] Database changes use new Flyway migrations; merged migrations are not edited.
- [ ] New behavior has unit and integration tests, including ownership checks.
- [ ] Production configuration keeps internal services private and secrets out of Git.
- [ ] Backend verification and clean-install rehearsal pass before the final demo.
- [ ] Code freeze is respected from 2027-01-11 at 20:00.
