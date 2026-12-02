# DeadlineMate — Student Assignment & Deadline Management API

DeadlineMate is a small backend application that helps students record assignments, monitor progress, receive deadline reminders, and export an academic progress report as a PDF.

## Features
- Register and log in; JWT-protected endpoints.
- Create, list, update, and delete assignments.
- Filter assignments by `pending`, `in_progress`, or `completed`.
- Dashboard counts for total, pending, in-progress, completed, overdue, and upcoming tasks.
- Scheduled deadline checks create in-app notifications for tasks due today or tomorrow.
- Download a PDF progress report.
- Dashboard statistics are cached for 60 seconds and invalidated when a task changes.

## Tech stack
Python, Flask, Flask-SQLAlchemy, SQLite, Flask-JWT-Extended, APScheduler, cachetools, ReportLab, pytest.

## Run locally with uv (recommended)
Python 3.10+ and [uv](https://docs.astral.sh/uv/) are required. `uv sync` creates the project virtual environment and installs the application dependencies plus the development/test dependency group from `pyproject.toml`.

```bash
# Install uv if it is not already installed (Linux/macOS)
curl -LsSf https://astral.sh/uv/install.sh | sh

# From the project root
git clone <your-public-repository-url>
cd deadlinemate
uv sync
cp .env.example .env
# Change SECRET_KEY and JWT_SECRET_KEY in .env before using outside a local demo.
uv run flask --app app init-db
uv run python seed.py
uv run python app.py
```

Run tests with `uv run pytest -q`. Run a one-off deadline check with `uv run flask --app app check-deadlines`.

**Dependency management:** `pyproject.toml` is the source of dependency declarations. Run `uv lock` to generate/update `uv.lock` when dependencies change, then commit both files. Run `uv sync --locked` after a lockfile has been generated and committed to ensure an exact, reproducible environment. This starter package does not include a generated lockfile; the first `uv sync` resolves dependencies for the current platform and creates `uv.lock` locally.

API base URL: `http://127.0.0.1:5000`.

Demo login: `demo@deadlinemate.local` / `DemoPass123!`.

The demo account is seeded for local evaluation only. Change or remove it before any public deployment. The scheduler checks deadlines every six hours while the app process is running. To trigger a check immediately, run `flask --app app check-deadlines` in another terminal.

## 5-minute demo path
1. Open `GET /api/health` and confirm the API responds.
2. Log in using `POST /api/auth/login` with the demo credentials. Copy `access_token`.
3. Send `GET /api/tasks` with header `Authorization: Bearer <token>`.
4. Create a task using `POST /api/tasks` with JSON such as `{"title":"Networks assignment","subject":"Computer Networks","due_date":"2026-12-10","status":"pending"}`. Use a future date when demoing.
5. Open `GET /api/dashboard` twice. The first response should show `cached: false`; the next may show `cached: true` within 60 seconds.
6. Download `GET /api/reports/progress.pdf` with the same Authorization header.
7. Open `GET /api/notifications`. To demonstrate reminders, create a task due today or tomorrow and run `flask --app app check-deadlines`.

## API reference
All request and response bodies use JSON except the PDF report. Protected endpoints require `Authorization: Bearer <JWT>`.

| Method | Endpoint | Purpose | Success |
|---|---|---|---|
| GET | `/api/health` | Health check | 200 |
| POST | `/api/auth/register` | Create account | 201 |
| POST | `/api/auth/login` | Get JWT | 200 |
| GET, POST | `/api/tasks` | List/create tasks | 200, 201 |
| GET, PUT, DELETE | `/api/tasks/{id}` | Read/update/delete one task | 200 |
| GET | `/api/dashboard` | Progress statistics | 200 |
| GET | `/api/reports/progress.pdf` | Download PDF report | 200 |
| GET | `/api/notifications` | List reminders | 200 |
| POST | `/api/notifications/{id}/read` | Mark reminder read | 200 |

Task statuses: `pending`, `in_progress`, `completed`. Dates must use `YYYY-MM-DD`.

## Capstone concepts implemented
| Concept from the brief | Where it is implemented |
|---|---|
| API endpoints | `app.py` routes under `/api/...`, with validation and HTTP status codes |
| Database | `User`, `Task`, and `Notification` SQLAlchemy models; SQLite persistence |
| Authentication | `/api/auth/register`, `/api/auth/login`, and `@jwt_required()` protected routes |
| Background jobs | `run_deadline_check()` and APScheduler six-hour interval |
| Reporting — PDF | `/api/reports/progress.pdf` uses ReportLab |
| Caching logic | `dashboard_cache` TTL cache and `invalidate_dashboard()` |

**Swaps:** None. All six selected concepts come from the original seven concepts in the capstone brief.

## Tests
```bash
uv run pytest -q
```

The tests cover health check, registration validation, protected-route access, task creation/listing, and user-level task isolation.

## Security and limitations
- Passwords are stored as hashes, never as plain text.
- JWT secrets are read from environment variables; do not commit `.env`.
- Each user can access only their own tasks and notifications.
- Use seeded/demo data only; do not add other people's personal data.
- The cache is in-memory and per application process; it is suitable for this small capstone, not a multi-instance production deployment.
- The scheduler runs inside the Flask process. For production, use a dedicated worker/scheduler and a persistent job queue.
- This capstone is an API-first backend. A mobile app and a pixel-perfect UI are intentionally out of scope.

## Future ideas
- Email reminders with an email provider.
- Calendar integration.
- CSV export and subject-wise analytics.
- Optional lightweight web interface.
