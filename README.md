# University Result Processing System (URPS)

A Django web application for processing and publishing university examination results. Faculty enter marks, the Exam Controller validates, approves and publishes them, and students view and print their results or ask for revaluation. It implements the functions in the project's SRS and DFDs (Levels 0 to 2).

Built with Django and SQLite only. No Docker, no Node and no extra packages are needed.

## Run it

You need Python 3.10 or newer.

```bash
git clone <your-repo-url>
cd urps-portal

python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py seed_demo        # demo curriculum, accounts and sample results
python manage.py runserver
```

Open http://127.0.0.1:8000.

## Demo accounts (password `demo1234` for all)

| Role | ID | Notes |
| --- | --- | --- |
| Student | `TMSL-2023-001` | Semester 5. Semesters 1 to 4 are published; semester 5 is waiting for marks. Semester 4 is still inside the 7-day revaluation window |
| Faculty | `FAC-001` | Teaches the CS courses |
| Faculty | `FAC-002` | Teaches MA, PH, CH, EE, ME and EC courses |
| Faculty | `FAC-003` | Teaches HU and OE courses |
| Controller | `EXAM-001` | Approves and publishes results, manages people and courses, runs reports |

There are 11 more students (`TMSL-2023-002` to `TMSL-2024-012`). Five have complete semester 5 marks that wait for the Controller, so approvals and reports have real data. Run `python manage.py seed_demo --reset` to restore the demo data at any time.

## Try the whole workflow

1. Sign in as `TMSL-2023-001`, open **My results**, choose semester 5. It says marks are pending and lists the missing subjects.
2. Sign out, sign in as `FAC-001`. Open **Marks entry**, pick CS401 and enter 45 as an internal mark: nothing is saved and the row shows an error. Enter valid marks (internal 0 to 40, external 0 to 60) for the demo student in CS401, CS402, CS403, CS404 and CS4E1 (**Fill sample marks** helps).
3. Sign in as `EXAM-001`. Open **Approvals**, review the semester 5 result, **Approve** it (or send it back with a note), then **Publish**.
4. Sign in as the student again. The result is visible and can be printed or saved as PDF. Open **Revaluation** and request a re-check of one course, with a reason.
5. As the Controller, open **Revaluation**, enter the revised external marks and accept. The published result is recalculated and the student is notified.
6. As the Controller, open **Reports** to see the result sheet, pass percentage, toppers and grade distribution, and export CSV. Open **People** and **Courses** to manage records.

## SRS and DFD coverage

| DFD process | Requirements | Where |
| --- | --- | --- |
| 1.0 User Management | FR-1.1 to 1.7 | Sign in with ID or email, role-based menus, 15-minute session timeout, logout, password change, account lockout after 5 wrong passwords, Controller adds and edits accounts (**People**) |
| 2.0 Student and Course Management | FR-2.1 to 2.8 | **People** and **Courses**: add, edit, delete, search, duplicate checks, confirmation messages, CSV import of students |
| 3.0 Marks Entry | FR-3.1 to 3.7 | **Marks entry**: own courses only, range checks (all-or-nothing save), correction log, locked after publication, faculty can view their entries |
| 4.0 Result Processing (4.1 to 4.6) | FR-4.1 to 4.8 | Missing marks report (Controller), validation of missing marks, mark corrections with a reason, total and grade, credit-weighted SGPA and CGPA, Pass/Fail and backlog count, approval and publication workflow |
| 5.0 Result Viewing and Revaluation (5.1 to 5.10) | FR-5.1 to 5.9 | **My results** (own published results only, printable marksheet), **Revaluation** (request, verification, window, accept or reject, status tracking) |
| 6.0 Report Generation | FR-6.1 to 6.5 | **Reports** (result sheet, statistics, CSV, print) and **Subject analysis** for faculty and the Controller |

Result states: Marks pending, Awaiting approval, Approved, Sent back or Rejected, Published. Editing marks after a send-back or after approval returns the result to the Controller. Published results are locked.

Non-functional items: passwords are hashed by Django, every form uses CSRF protection, every page checks the user's role, students only ever see their own published results, CSV export neutralises spreadsheet formulas, and marks entry, approvals, revaluation and account changes are written to an audit log (visible on the Controller dashboard and in the Django admin).

## Tests

```bash
python manage.py test portal
```

59 automated tests cover grade boundaries, SGPA rounding, marks validation, the approval workflow, revaluation rules, reports, role-based access, login lockout and account management.

## Settings you may want to change

Everything college-specific is at the bottom of `config/settings.py`:

| Setting | Meaning |
| --- | --- |
| `GRADES` | Grade scale: (minimum marks, letter, grade points) |
| `PASS_POINT` | Grade points needed to pass a course |
| `MAX_INTERNAL`, `MAX_EXTERNAL` | Maximum internal and external marks |
| `REVAL_WINDOW_DAYS` | Default revaluation window in days. The Exam Controller changes it on the **Settings** page |
| `MAX_LOGIN_ATTEMPTS`, `LOCKOUT_MINUTES` | Account lockout rule |

The sample curriculum is in `portal/curriculum.py`. For anything beyond a demo, set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0` and `DJANGO_ALLOWED_HOSTS` in the environment, and change the demo passwords. The Django admin is at `/django-admin/`; create a superuser with `python manage.py createsuperuser`.

## Project layout

```
config/            Django settings, root URLs, WSGI/ASGI
portal/models.py   User (3 roles), Course, Marks, Result, Revaluation, Notification, AuditLog
portal/services.py All business rules: grading, workflow, revaluation, reports
portal/views.py    Pages for the three roles
portal/forms.py    Sign-up, profile, person and course forms with validation
portal/templates/  HTML templates (front end)
portal/static/     CSS and JavaScript
portal/tests.py    Automated tests
portal/management/commands/seed_demo.py   Demo data
```

## Push to GitHub

```bash
git init
git add .
git commit -m "URPS result processing prototype"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```

`db.sqlite3` and `venv/` are ignored by `.gitignore`, so each person creates their own database with `migrate` and `seed_demo`.

## Prototype limits

- SQLite is used for simplicity. Switch the `DATABASES` setting to PostgreSQL or MySQL for real use.
- Marksheets and reports are saved as PDF through the browser's Print dialog (Save as PDF), which keeps the project free of extra dependencies.
- Emails are not sent. Notifications appear inside the portal.
- The sample subjects and marks are generated for demonstration. They are not official results.
