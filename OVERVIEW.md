# My 10x Solution - Mayank Srivastava

## 1. What problem am I solving?

Students commonly track assignments, lab work, and project submissions through a mixture of notebooks, spreadsheets, and messaging applications. Because deadlines and progress information are spread across different places, students can overlook upcoming work and spend unnecessary time checking what is pending, in progress, or completed. It can also be difficult to prepare a clear summary of academic work when needed.

DeadlineMate is a centralized assignment and deadline management backend. It allows a student to create an account, record academic tasks with subjects and due dates, update their progress, review dashboard statistics, receive automatic in-app deadline reminders, and download a PDF progress report. The project uses demo data and is intended as a focused capstone, not as a public student information system.

**Who has this problem?** Students who manage multiple assignments, practical records, and project submissions at the same time.

**10x claim:** DeadlineMate aims to make checking academic workload and preparing a progress summary substantially faster by keeping task information in one place and generating reminders and reports automatically. The improvement can be measured by comparing the time needed to manually prepare a task summary with the time needed to download the generated PDF.

**Non-goal:** This version will not include a mobile application, a complex front end, real email/SMS delivery, or integrations with university portals.

## 2. How did I implement my solution?

The backend is written in Python using Flask. It exposes JSON API endpoints for account registration, login, task management, dashboard statistics, and notifications. SQLite stores users, tasks, and notifications through SQLAlchemy models. Passwords are stored as hashes. After login, the API returns a JWT access token; protected endpoints require that token and restrict each user to their own records.

A background scheduler checks every six hours for incomplete tasks due today or tomorrow. It creates in-app notifications and avoids creating duplicate reminders for the same task and due date. The dashboard endpoint calculates task totals and status counts. Its result is cached for 60 seconds and the cache is invalidated when a task is created, updated, or deleted. The reporting endpoint uses ReportLab to generate a PDF containing task counts and assignment details.

### Capstone concepts implemented

1. **API endpoints:** Flask routes provide validated HTTP operations and meaningful status codes.
2. **Database:** SQLAlchemy models persist users, tasks, and notifications in SQLite across restarts.
3. **Authentication:** JWT login protects task, dashboard, report, and notification endpoints.
4. **Background jobs:** APScheduler runs periodic deadline checks and creates in-app reminders.
5. **Reporting — PDF:** ReportLab generates a downloadable academic progress report.
6. **Caching logic:** Dashboard statistics are cached for 60 seconds and invalidated after task changes.

**Swaps:** None. Six concepts are selected from the original seven concepts in the capstone brief.

### How to run

1. Install Python 3.10 or newer and install [uv](https://docs.astral.sh/uv/).
2. From the project root, run `uv sync`. This creates `.venv` and installs dependencies declared in `pyproject.toml`.
3. Copy `.env.example` to `.env` and set strong random values for `SECRET_KEY` and `JWT_SECRET_KEY`.
4. Run `uv run flask --app app init-db`.
5. Run `uv run python seed.py` to insert demonstration data.
6. Run `uv run python app.py`; the API will be available at `http://127.0.0.1:5000`.
7. Run the tests with `uv run pytest -q`.
8. Use the README's 5-minute demo path to log in, inspect tasks and dashboard statistics, and download the PDF report.

**Dependency management:** `pyproject.toml` declares runtime and development dependencies. Generate and commit a platform-resolved `uv.lock` using `uv lock`; thereafter, `uv sync --locked` installs the exact locked versions. This starter package does not ship a generated lockfile because package-index access was unavailable when it was assembled.

The demo login is `demo@deadlinemate.local` with password `DemoPass123!`. It is for local evaluation only.
