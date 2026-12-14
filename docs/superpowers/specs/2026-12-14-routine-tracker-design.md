# Routine Tracker — Design

Date: 2026-12-14 · Status: approved to build (functionality first; UI/UX finalized later by the owner)

## 1. Intent

A personal daily routine tracker the owner uses every day, from phone and laptop, to stay consistent.
Single user, full-featured, real backend: every piece of data lives in PostgreSQL on a server —
nothing is stored in the browser except a "this device is unlocked" cookie.

The owner is a Python backend developer, so the backend is also a portfolio piece: clean FastAPI
structure, tests, migrations, CI, and a real LLM integration.

The owner directs the **look** (UI/UX). Everything else is delegated to the builder. The build must
need **no manual work** from the owner except the few steps in §12.

## 2. Goals, non-goals, anti-goals

**Goals**
- Track routines of four types, see today's progress, keep streaks, review stats, journal the day.
- Use it from phone (installable PWA, push reminders) and laptop.
- AI help: weekly review, plain-English quick add, goal-to-plan.
- Production practices: validation, error handling, tests, migrations, env config, CI, API docs.

**Non-goals**
- Multiple users, sign-up, email, OAuth. Native mobile apps. Offline mode. Social features.

**Anti-goals (failure even if it "works")**
- Data stored in the browser (localStorage/IndexedDB) instead of the database.
- The site open to anyone who finds the URL.
- Losing history: no hard deletes of entries when a routine is archived or paused.
- UI decisions baked into logic so the owner cannot restyle without code surgery.

## 3. Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **A. One Vercel project: FastAPI serves `/api/*`; React (Vite) SPA built into `public/` and served by Vercel's CDN** | One deploy, same origin (simple cookies, no CORS), free Hobby plan, Vercel account already connected | **Picked** |
| B. Two Vercel projects (FastAPI + static SPA) joined by rewrites | Also works; two deploys and two configs | Fallback if A's single build fails |
| C. Server-rendered Jinja/HTMX | Less JS, but drag-reorder, live timer, charts, push service worker and theming are clumsy | Rejected |

Database: **Neon Postgres (free plan) via the Vercel Marketplace** — picked. SQLite is not durable on
serverless; Supabase/Railway need separate accounts (manual work).

## 4. Final feature list

Numbering follows the conversation. 1, 3, 4 (sign-up, password email, Google login) were dropped and
replaced by the PIN lock. 19 (email) became a push notification.

**Access**
- PIN lock: enter a PIN/passphrase once per device; device stays unlocked (≈400-day cookie).
- First-run setup protected by a one-time `SETUP_TOKEN`; change PIN; list devices; lock this device;
  revoke all devices. Brute-force protection: 5 wrong tries → 15-minute lockout.

**Settings (2)**: display name, timezone (default `Asia/Kolkata`), week start (default Monday),
theme (default **Shinobi Ember**), custom theme colors, daily-summary time, reminder on/off.

**Routines (5–9)**
- Create, edit, pause/resume, archive/unarchive, delete (delete = only if no entries; otherwise archive).
- Types: `check` (yes/no), `count` (target N + unit), `duration` (target minutes, built-in timer),
  `time` (target clock time, e.g. "wake up by 6:00").
- Schedule: `daily`, `weekdays` (chosen days), `times_per_week` (N per week, any days).
- Time of day: morning / afternoon / evening / anytime. Optional reminder time.
- Categories with color + icon (CRUD). Drag to reorder routines (persisted `position`).

**Today (10–13)**
- Today's due routines grouped by time of day; one-tap check, +/− counters, start/stop timer,
  "log time now" for time-type; progress ring.
- Edit past days (from routine start date up to today; never the future).
- Skip a day with a reason (sick / travel / rest / other) — neutral for streaks.
- Daily journal: mood 1–5, energy 1–5, sleep hours, free-text note.

**Stats (14–17)**: current & best streak per routine; calendar heatmap (per routine and overall);
weekly/monthly completion charts; best and worst weekday; export all data as JSON and entries as CSV.

**Reminders (18–19)**: Web Push at each routine's reminder time if not done yet; daily summary push.

**AI (20–22)**: weekly AI review; plain-English quick add → routine draft to confirm;
goal → suggested routine plan to pick from.

**Motivation (24)**: badges for milestones + XP/levels.

**App (23)**: responsive (phone + laptop), installable PWA, theme system (see §9).

## 5. Architecture

```
repo root
├── app/                 FastAPI package (Vercel detects app/main.py)
│   ├── main.py          app factory, routers under /api, error handlers, SPA fallback
│   ├── core/            config (pydantic-settings), security (PIN hash, device tokens), errors
│   ├── db/              engine/session, base
│   ├── models/          SQLAlchemy 2.0 typed models
│   ├── schemas/         Pydantic v2 request/response models
│   ├── services/        pure domain logic: schedule, completion, streaks, stats, badges, xp,
│   │                    reminders, push, ai
│   └── routers/         auth, settings, categories, routines, today/entries, journal, stats,
│                        export, push, ai, gamification, internal
├── alembic/             migrations
├── tests/               pytest (unit + API, real Postgres)
├── frontend/            React 18 + TypeScript + Vite SPA (PWA)
├── scripts/vercel_build.py   build frontend → public/, run `alembic upgrade head`
├── pyproject.toml       deps + ruff + pytest config + [tool.vercel.scripts] build
├── docker-compose.yml   local Postgres for development
└── .github/workflows/ci.yml
```

- **Backend**: Python 3.12+, FastAPI, SQLAlchemy 2.0 (**sync** engine, psycopg 3 driver —
  simpler and plenty fast for one user; endpoints run in FastAPI's threadpool), Alembic,
  Pydantic v2, pydantic-settings, argon2 (PIN hashing), pywebpush, anthropic SDK.
- **Serverless DB connections**: Neon pooled URL; SQLAlchemy `NullPool` in production
  (`prepare_threshold=None` for PgBouncer transaction mode); normal pool locally.
- **Frontend**: React 18 + TypeScript + Vite, React Router, TanStack Query, dnd-kit (reorder),
  Recharts (bar/line), custom SVG (ring, heatmap), vite-plugin-pwa (`injectManifest`, push handler).
- **Same origin**: the SPA calls `/api/*` with `credentials: "include"`; no CORS in production.
  In dev, Vite proxies `/api` to `localhost:8000`.
- **API docs**: FastAPI's `/api/docs` (OpenAPI) — available only to unlocked devices in production.

## 6. Data model (PostgreSQL)

All tables have `id` (UUID PK), `created_at`, `updated_at` (timestamptz) unless noted.

- `app_settings` — single row (`id = 1`, integer): `display_name`, `timezone`, `week_start` (0=Mon),
  `theme` (string key), `custom_theme` (JSONB, nullable), `daily_summary_time` (time, nullable),
  `reminders_enabled` (bool), `pin_hash` (nullable), `failed_unlocks` (int), `locked_until` (timestamptz).
- `device_sessions` — `token_hash` (unique, SHA-256 of a 32-byte random token), `label`
  (from User-Agent), `last_seen_at`, `expires_at`, `revoked_at`.
- `categories` — `name` (unique), `color` (hex), `icon` (string key), `position`.
- `routines` — `name`, `description`, `type` (check|count|duration|time), `target_count`, `unit`,
  `target_minutes`, `target_time`, `time_of_day` (morning|afternoon|evening|anytime),
  `schedule_type` (daily|weekdays|times_per_week), `weekdays` (int[] of 0–6, Mon=0),
  `times_per_week`, `category_id` (FK, nullable, SET NULL), `icon`, `reminder_time` (nullable),
  `start_date`, `status` (active|paused|archived), `paused_at` (date, nullable), `position`.
  DB check constraints enforce type ↔ target consistency.
- `entries` — one per (routine, date): `routine_id` (FK CASCADE), `date`, `value` (int: count or
  minutes), `done` (bool, for check), `logged_time` (time, for time-type), `skipped` (bool),
  `skip_reason`, `note`, `timer_started_at` (timestamptz, nullable). Unique (`routine_id`, `date`).
- `journal_entries` — `date` (unique), `mood` (1–5), `energy` (1–5), `sleep_hours` (numeric 3,1), `note`.
- `push_subscriptions` — `endpoint` (unique), `p256dh`, `auth`, `user_agent`, `last_success_at`,
  `failure_count`.
- `notification_log` — `kind` (routine_reminder|daily_summary|weekly_review), `routine_id`
  (nullable), `local_date`, `sent_at`. Unique (`kind`, `routine_id`, `local_date`) → idempotent sends.
- `ai_reviews` — `period_start` (date, unique), `period_end`, `content` (text), `model`, `stats` (JSONB).
- `ai_usage` — `local_date` (unique), `calls` (int) → daily cap on AI calls.
- `badges` — `code`, `routine_id` (nullable), `earned_at`. Unique (`code`, `routine_id`).

## 7. Domain rules (the part that needs unit tests)

- **"Today"** is always computed in the settings timezone, never the server's.
- **Due**: a routine is due on date D if `status == active`, `start_date <= D`, and
  - `daily`: every day; `weekdays`: weekday(D) in `weekdays`;
  - `times_per_week`: every day of the week until the week's completions reach `times_per_week`;
    after that it shows as "weekly goal met" and is not counted as due for the rest of the week.
- **Completed** (per entry): check → `done`; count → `value >= target_count`;
  duration → `value >= target_minutes`; time → `logged_time <= target_time` ("late" if after: logged,
  shown as late, counts as not completed).
- **Skipped** days are neutral: not due, don't break or extend streaks.
- **Pause/resume**: on resume, the builder back-fills `skipped` entries with reason `paused` for
  every day that would have been due while paused (so history and streaks stay correct).
- **Streak (daily/weekdays)**: consecutive due days, walking back from today, that are completed;
  skipped days are passed over; today not yet completed does not break the streak.
  **Best streak**: longest such run in history.
- **Streak (times_per_week)**: counted in weeks: consecutive weeks meeting the target; the current
  week counts once met and never breaks the streak while still in progress.
- **Completion %** for a period = completed due routine-days ÷ due routine-days (skips excluded).
- **XP**: +10 per completion, +5 for an on-time time-type, +20 for a perfect day (all due done).
  Level n needs `50 · n · (n − 1)` total XP (level 1 at 0).
- **Badges**: first completion; per-routine streaks 3/7/14/30/60/100/365; perfect day; perfect week;
  100 total completions; 7-day journal streak. Awarded once, when first earned, on entry write.

## 8. API outline (all JSON under `/api`)

- `GET /health` (public). `GET /auth/status` → `{pin_set, unlocked}` (public).
- `POST /auth/setup {setup_token, pin}`, `POST /auth/unlock {pin}`, `POST /auth/lock`,
  `POST /auth/revoke-all`, `PUT /auth/pin {current_pin, new_pin}`, `GET /auth/devices`.
- `GET/PUT /settings`.
- `GET/POST /categories`, `PATCH/DELETE /categories/{id}`.
- `GET /routines?status=`, `POST /routines`, `GET/PATCH/DELETE /routines/{id}`,
  `POST /routines/{id}/pause|resume|archive|unarchive`, `PUT /routines/order {ids: [...]}`.
- `GET /today?date=` → due routines grouped by time of day with entry state + progress summary.
- `PUT /entries/{routine_id}/{date}` (set done / value / logged_time / skipped+reason / note),
  `POST /entries/{routine_id}/{date}/timer/start|stop`, `DELETE /entries/{routine_id}/{date}`.
- `GET/PUT /journal/{date}`, `GET /journal?from=&to=`.
- `GET /stats/overview?period=week|month&date=`, `GET /stats/routines/{id}`,
  `GET /stats/heatmap?routine_id=&from=&to=`.
- `GET /export.json`, `GET /export/entries.csv`.
- `GET /push/public-key`, `POST /push/subscribe`, `DELETE /push/subscribe`, `POST /push/test`.
- `POST /ai/quick-add {text}` → routine draft; `POST /ai/plan {goal}` → drafts;
  `GET /ai/reviews`, `POST /ai/reviews/generate`.
- `GET /gamification` → XP, level, badges.
- `POST /internal/tick` — `Authorization: Bearer $CRON_SECRET` only; sends due reminders,
  the daily summary, and generates the weekly review. Idempotent (via `notification_log`).

Errors: one JSON shape `{"error": {"code", "message", "details"}}`; 422 for validation,
401 locked, 404, 409 conflicts, 429 rate/AI limits, 503 AI unavailable.

## 9. Frontend

- Pages: Lock / First-run setup, **Today** (home), Routines (manage, reorder, archive),
  Routine editor (create/edit, with AI quick add), Routine detail (streaks, heatmap),
  Stats, Journal, Coach (weekly reviews, goal planner), Settings (profile, theme,
  notifications, PIN & devices, categories, export).
- **Theme system**: every color, the font and corner radius come from CSS variables
  (`--bg, --card, --text, --muted, --accent, --accent-ink, --done, --warm, --radius, --font`),
  exactly the tokens of the theme preview. Themes are data (a TS object per theme); the custom
  theme is stored in `app_settings.custom_theme`. Default: **Shinobi Ember**
  (`#0F0F11 / #1A1A1E / #F4F1EC / #A8A29E / #FF7A1A / #0F0F11 / #FF7A1A / #FACC15`, Space Grotesk, 6px).
  Bundled themes: Shinobi Ember, Midnight Focus, Sunrise, Zen Garden, Sakura Night, Stardust;
  more will be added from the owner's colors.
- The Today screen follows the approved preview layout (header + quick-add, progress card with
  ring and 7-day strip, grouped routine rows, bottom nav). **Final visual polish is deferred to
  the owner**; build clean, accessible, theme-driven components so restyling touches CSS only.
- Accessibility: real buttons/labels, 44px touch targets, 4.5:1 text contrast in bundled themes.

## 10. Reminders & scheduling

- `POST /api/internal/tick` is triggered every 15 minutes by a Vercel schedule (`vercel.json`).
  If the Hobby plan refuses that frequency, fall back to the most frequent allowed schedule and
  document that reminders may arrive late.
- Each tick: for each active, due, not-completed routine whose `reminder_time` falls in the last
  window (settings timezone) and has no `notification_log` row → send push; daily summary at
  `daily_summary_time`; weekly review once per week after the week ends.
- Web Push via VAPID (`pywebpush`); expired subscriptions (404/410) are deleted.
  iOS requires the PWA to be installed to the home screen.

## 11. AI

- Anthropic Python SDK pointed at **Vercel AI Gateway** (`base_url=https://ai-gateway.vercel.sh`).
  Auth: the Vercel OIDC token in production (no key to manage; per Vercel docs, from the
  `x-vercel-oidc-token` request header or `VERCEL_OIDC_TOKEN`), `AI_GATEWAY_API_KEY` locally.
- Model: a current fast Claude model through the gateway; exact model id and SDK usage are
  settled at implementation time from the claude-api reference and the gateway's model list.
- Structured output via a tool/JSON schema, validated with Pydantic; invalid output → 503 with a
  friendly message, never a crash.
- Prompts get aggregates only (routine names, completion rates, streaks, mood/energy/sleep
  averages) — not raw journal notes.
- Daily cap (`ai_usage`, default 30 calls/day), 20-second timeout, all AI behind an `LLMClient`
  interface with a fake for tests.

## 12. Deployment & the owner's only manual steps

- Vercel project (framework `fastapi`) on the owner's connected account; env vars set through the
  Vercel connector: `DATABASE_URL` (from Neon), `SETUP_TOKEN`, `CRON_SECRET`, `VAPID_PUBLIC_KEY`,
  `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT`, `AI_MODEL`, `ENV=production`.
- Build (`scripts/vercel_build.py`): `npm ci && npm run build` in `frontend/` → copy to `public/`;
  `alembic upgrade head`.
- **Owner's manual steps (unavoidable)**: (1) approve adding the free Neon database to the Vercel
  project (≈1 minute, exact clicks provided); (2) open the one-time setup link and choose a PIN;
  (3) on the phone: add to home screen, allow notifications.

## 13. Quality bar

- Backend: ruff (lint + format), pytest against a real Postgres (local 16 / CI service container),
  table-driven unit tests for every rule in §7, API tests for every router; target ≥ 85% coverage
  on `app/services`.
- Frontend: TypeScript strict, ESLint, Vitest + React Testing Library for key components,
  Playwright smoke test (unlock → check a routine → see progress update).
- CI: GitHub Actions on every push (backend + frontend jobs).
- Secrets never committed; `.env.example` documents every variable.

## 14. Working agreement

- All work on branch `claude/beautiful-curie-vvrqa6`; commit and push after every finished task.
- The implementation plan's checkboxes are the source of truth for progress, so work resumes
  after usage limits (a scheduled check-in wakes the session and continues from the plan).

## 15. Left to the builder

Exact library versions; file-level structure inside the folders above; SQL indexes; how the SPA
fallback is wired on Vercel (verify `public/` + FastAPI routing at deploy, fallback = approach B);
seed/demo data for local development; component breakdown of the UI.
