# Prostuti — Python + Django Full-stack project

Original frontend source: https://github.com/im-nayeem106-dot/weblabproject
Original HTML/CSS and Bengali UI retained, with frontend scripts connected to Django APIs.
No changes were pushed to the original repository. This is a separate local development version.

## MySQL version: quick start (Windows)

1. Install and start MySQL Server (Django 5.2 supports modern MySQL; use MySQL 8). MySQL Workbench is a GUI, not a server.
2. Install Python and extract this ZIP. Edit `db_config.json` with your local MySQL username, password, port, host and database name. The defaults are a local root account, blank password and port 3306; adjust to your actual installation.
3. Double-click **start.bat**. On first run it installs Django/mysqlclient, creates the database, migrates all tables, seeds the sample data and starts the server. Keep the terminal running.
4. Open http://127.0.0.1:8000/ and log in using the demo accounts below.
5. Website administration: http://127.0.0.1:8000/admin.html
6. Full Django administration: http://127.0.0.1:8000/django-admin/

Do not use Live Server or open HTML files directly. If MySQL authentication fails, correct db_config.json and try setup.bat again. A database user must have permission to create the database and tables, or an administrator must create the database and grant permissions. Use a dedicated restricted database user for non-demo use.

## Demo logins (fictional local data only)

All six accounts use the local demonstration password **DemoPass!2026**.

| Name | Email | Role |
|---|---|---|
| Jim | jim@prostuti.test | Student |
| Mahfuz | mahfuz@prostuti.test | Student |
| Ramisa | ramisa@prostuti.test | Student |
| Jannatul | jannatul@prostuti.test | Student |
| Naim | naim@prostuti.test | Student |
| Demo Admin | admin@prostuti.test | Staff administrator |

These are invented records using the names requested, not real people or verified accounts. Change passwords/remove demo users before production.

## Database input (CRUD)

1. Login as Demo Admin.
2. Go to admin.html and the Student Management tab.
3. Enter name, email, password, class, board and group, then Save student. Data is inserted into MySQL via Django ORM.
4. Click Edit beside a student to change details. Leave password blank to preserve the old one.
5. Students can also register and fill in onboarding themselves.
6. Use Django Admin for full CRUD on related models, or MySQL Workbench to inspect the data. Passwords should always be set via Django, not plain-text SQL.

## Manual setup commands

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe setup_database.py
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_demo
.venv\Scripts\python.exe manage.py runserver
```

Linux/macOS: use python3 and .venv/bin/python instead. The mysqlclient build may require the system MySQL client development libraries.
Override the local DB config with environment variables MYSQL_NAME, MYSQL_USER, MYSQL_PASSWORD, MYSQL_HOST, MYSQL_PORT if desired.

## SQL files

- `create_database.sql`: creates the empty MySQL database (optional if using setup_database.py).
- `Prostuti-MySQL-Data.sql`: actual demo row INSERT statements exported from the Django models. Import **only after running manage.py migrate, on a fresh database, and instead of seed_demo**. It is a data-only dump with DB creation, not an independent table schema; Django migrations provide the complete schema and constraints. If using a different database name, edit USE and CREATE DATABASE statements first.
- Do not use both the SQL data import and seed_demo on one database. The recommended install is setup.bat; you do not need to import SQL manually.
- Use MySQL Workbench to explore the database. To see students and profile fields:

```sql
USE prostuti_db;
SELECT u.id, u.first_name AS name, u.email,
       p.class_level, p.board, p.plan
FROM auth_user u
JOIN learning_profile p ON p.user_id = u.id
WHERE u.is_staff = 0;
```

## Backend structure

- manage.py — Django management commands
- config/settings.py — environment, authentication, MySQL
- config/urls.py — frontend routes and API routing
- config/wsgi.py — WSGI entry point
- learning/models.py — database models and relationships
- learning/views.py — API business logic, validations, authorization, serialization
- learning/admin.py — Django ORM management interface
- learning/migrations — database migrations
- learning/seed.json — original educational samples (4 subjects, 6 chapters, 7 topics, 12 questions)
- learning/management/commands/seed_content.py — idempotent educational content import
- learning/management/commands/seed_demo.py — sample user, profile, progress, group and transaction data
- db_config.json — MySQL connection parameters
- setup_database.py — create database
- learning/tests.py — Django integration tests
- frontend/ — original HTML, CSS, Bengali UI and updated JS
- private_uploads/ — created on demand for group media, accessible only to group members

## Functional modules

- Email/password registration and session-based login/logout. Django hashes passwords, checks CSRF, and restricts admin pages to staff.
- Onboarding profile, per-student progress, bookmarks, tasks, private study notes and history; backend stores records, not LocalStorage.
- Subjects, chapters and topics in relational tables. Staff can add lessons in the existing admin page; full CRUD (including content, questions, tests and users) via Django admin.
- Timed and practice exams: server selects questions, stores answers, checks the deadline and computes scores. Correct answers are not returned at the start of a timed exam; review returned after submission. Practice returns feedback when an answer is selected.
- Room creation, join by invite code, owner adds registered email addresses, 3–4 person capacity. Messages, replies, one vote per poll, reactions and restricted media (JPG/PNG/WebP, MP4/WebM, PDF, max 10 MB). Other users' messages refresh via four-second HTTP polling, not fake replies or WebSocket.
- Staff CSV question import, exam publish/unpublish, user suspend/activate, contact submissions, manual bKash/Nagad requests with unique TrxID and server-derived amount.
- Admin manual approval activates the subscription for 30 or 365 days; Free/Standard/Premium room limits 1/3/unlimited, Free two timed exams per day.

## API reference

All POST calls use application/json and the Django CSRF cookie/header, except multipart chat attachment upload. Sessions use HttpOnly cookies. Browser code is same-origin. Protected routes need authenticated users; admin routes additionally require staff.

| API | Method | Function |
|---|---|---|
| /api/bootstrap.js | GET | Database-backed frontend bootstrap (private/no-store) |
| /api/register | POST | Student accounts |
| /api/login | POST | Start session |
| /api/logout | POST | End session |
| /api/learning | POST | Profile, bookmarks, notes, tasks |
| /api/progress | POST | Mark topic completed |
| /api/exams/start | POST | Begin attempt |
| /api/exams/:uuid/answer | POST | Store answer |
| /api/exams/:uuid/finish | POST | Score and persist result |
| /api/rooms | GET | My rooms and messages |
| /api/rooms/create | POST | Create group |
| /api/rooms/join | POST | Join via code |
| /api/rooms/:uuid/members | POST | Owner adds registered account |
| /api/rooms/:uuid/messages | POST | Message, attachment, reply or poll |
| /api/messages/:uuid/react | POST | Toggle reaction |
| /api/messages/:uuid/vote | POST | Vote in poll |
| /api/media/:uuid | GET | Protected attachment |
| /api/plans | POST | Submit manual payment request |
| /api/contact | POST | Support message |
| /api/admin/students | POST | Add a student |
| /api/admin/students/:id/edit | POST | Update a student |
| /api/admin/students/:id/toggle | POST | Suspend or activate |
| /api/admin/questions | POST | Import validated MCQ rows |
| /api/admin/lessons | POST | Create topic |
| /api/admin/exams | POST | Create published exam |
| /api/admin/exams/:key/toggle | POST | Publish/unpublish |
| /api/admin/plans/:uuid | POST | Verify/reject manually |

## Database relationships

```text
User ─ 1:1 ─ Profile
User ─ 1:N ─ Bookmark, Note, LessonProgress, Attempt, PlanRequest
Subject ─ 1:N ─ Chapter ─ 1:N ─ Topic
Subject ─ 1:N ─ Question, Exam
User ─ M:N ─ Room (through Membership)
Room ─ 1:N ─ Message ─ 1:N ─ Reaction, Vote
Message ─ N:1 ─ Message (reply)
Contact (independent support records)
```

## Testing

Run against MySQL locally: `python manage.py test` (database user needs test database creation privileges).

Six Django integration tests passed in the isolated SQLite test configuration, including the new demo seed and Add/Edit Student flows. The normal application always uses MySQL. JavaScript syntax checks passed. Live MySQL connection, SQL import, and full browser end-to-end testing were not possible in the build environment. The SQL data export was generated from the validated Django data and is intended for the migrated MySQL tables. Run the MySQL tests locally before deployment.

## Limitations / next steps

This is a local academic MVP, not a production deployment. Google OAuth is disabled until real credentials are supplied; demo sign-in is disabled. No provider API calls or real payment collection; staff must independently verify transactions. Original PDF lessons are generated printable sheets and book previews, not separately supplied real PDF books. Existing educational sample texts are available to all signed-in students; some premium-only content gating and support/media quotas are not implemented. The original CSV UI handles simple comma-separated rows, not quoted multi-line CSV. Chat polling shows recent 100 messages and is not WebSocket/live presence. The app has no exam resume after page reload. Existing public demo artwork and marketing text remain. Some UI uses synchronous XMLHttpRequest for simple integration; migrate to async fetch for production. No claim of real proctoring or secure anti-cheating exam. Use test data only.

Before production: configure environment secrets, real database/storage, HTTPS, rate limiting, email verification, content policies/escaping, performance and full browser/security testing. Do not expose Django development server or default local secret publicly.
