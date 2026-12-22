# What was fixed

## Connection problems (frontend <-> backend)
| Problem | Fix |
| --- | --- |
| Users were logged out every 15 minutes: access tokens were never refreshed. | `lib/api.ts` refreshes the token on 401 (one shared request, then retries) and `restoreSession()` restores a session from the refresh cookie on page load. |
| Axios never sent/received the refresh cookie (`withCredentials` missing). | Enabled. |
| Logout never revoked the refresh token (CSRF header missing, error swallowed). | Logout sends `X-CSRF-Token`. The CSRF token is also returned in login/register/refresh responses for cross-origin use. |
| Cross-site cookies (Vercel -> Render) are blocked by Safari/Chrome. | The browser now calls its own origin; `frontend/src/app/api/[...path]/route.ts` proxies to Django (`BACKEND_ORIGIN`). It also restores Django's trailing slashes, which `next.config` rewrites strip (that caused a redirect loop). |
| `localhost` vs `127.0.0.1` mismatch in `.env.local`. | Default is now `/api` through the proxy. |
| Backend sends numeric ids and money strings; frontend expected string ids and numbers. | Normalizers in `lib/*.ts` convert once at the boundary. Member `id` is now the *user* id (it was the membership id). |
| `lib/dashboard.ts` used an unimported `getEndpoint`: the frontend did not compile. | Rewritten; typecheck and `next build` pass. |
| Uploaded avatars/receipts returned 404 in production. | Django serves `/media/` (`DJANGO_SERVE_MEDIA`). |
| `byCurrency` lives beside `summary` in the dashboard payload. | Merged when normalizing so other-currency balances show. |

## Backend bugs
- **Editing/deleting an expense crashed on PostgreSQL** (`FOR UPDATE cannot be applied to the nullable side of an outer join`). Fixed with `select_for_update(of=("self",))`; reproduced and verified on PostgreSQL (16 tests failed before, 0 after). SQLite hides this bug, so run tests on PostgreSQL.
- Group type was never saved: added `Group.group_type` (+ migration).
- Members could not leave a group: they now can (admins still remove others).
- Delete account had no endpoint: added `POST /api/auth/delete-account/` (password required, blocked while a balance is unsettled, anonymises the account, hands over admin role, deletes solo groups).
- Settings: dead duplicate `CORS_ALLOWED_ORIGINS`, duplicate Render hostname block, `apps.dashboard` not installed, `FRONTEND_BASE_URL` defaulted to production in dev (broke 2 tests).

## Dummy data removed
Deleted `dashboard/mockData`, `settlement/mockData`, `profile/mockData` (the "Aarav Sharma" profile), the demo/preview banners, the silent "fall back to mock on any error" behaviour in every API layer, and the unused "sound effects" toggle. Every screen now loads real data and shows real errors with a retry.

## Buttons that did nothing / were missing, now working
- **Add expense** (new): equal / exact / percentage splits with validation.
- **Create group**: real API, type, currency, optional members.
- **Invite friends**: add by email, create an email-restricted invite for people not on SplitX, real link + QR.
- **/invite/[token]** page (QR/links used to 404): login/register with `?next=` return, preview, join.
- **Scan receipt**: real upload + OCR, review/correct, confirm, then straight into the expense form with the receipt attached. Works without Tesseract (manual entry).
- **Group details**: expense list, delete expense, remove member, leave group, delete group.
- **Settlement**: rebuilt on the per-group backend: record a payment, request payment, settle all, mark as paid/received, cancel, history filters. Currency-aware (was hardcoded INR / Asia/Kolkata).
- **Notifications bell**: now shows real pending payment requests.
- **Profile**: edit profile, avatar upload, change password (then signs out), settings saved to the account with rollback on failure (+ currency, reminders, visibility), delete account.

## Verified
- Backend: 406 tests pass on PostgreSQL.
- Frontend: `tsc` and `next build` pass.
- 20-step browser test (Playwright/Chromium) against real Django + Postgres + the built Next app: registration, groups, invites, expenses, receipts, settlements, token refresh, logout, profile, account-deletion guard.

## Notes
- SplitX records payments; it does not move money. The settlement UI now says so.
- New accounts default to USD (backend default). Totals are shown in the preferred currency, other currencies in a note; change it under Profile > Settings.
- The landing page hero is a static product illustration, left as is.
- Dark mode and the chosen preset avatar are stored per account on the device (no backend field).

## Theme, avatars, invite links
- Dark mode is app-wide (`context/ThemeContext.tsx`); it is remembered per browser.
- Preset avatars are saved to the account (`User.avatar_preset`, migration `accounts/0003`; run `python manage.py migrate`).
- Uploaded pictures load through `/media/` on the frontend's own address.
- Invite links and QR codes use the address the app is open on. Emailed invitations still use `FRONTEND_BASE_URL`.
