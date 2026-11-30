
# University Result Processing System (URPS)

A web-based University Result Processing System developed using Django to simplify the management, processing, approval and publication of university examination results.

The system provides separate access for students, faculty and the examination controller. Faculty can enter marks, the controller can review and approve results, and students can view their published marksheets and request revaluation.

---

## Project Links

| Resource | Link |
|---|---|
| GitHub Repository | [URPS Repository](https://github.com/Sourasree-pramanik18110/urps-portal) |
| GitHub Pages | [URPS Project Landing Page](https://sourasree-pramanik18110.github.io/urps-portal/) |
| Live Application | See the latest demo link below |

### Live Demo

> **Note:** The live application is hosted through Cloudflare Quick Tunnel. The URL is temporary and may change whenever the tunnel is restarted. The latest link will be updated here.

**Current Demo URL:**  
https://tex-bench-assuming-blue.trycloudflare.com

The live application requires the Django backend and Cloudflare Tunnel to be running on the host computer.

---

## Project Overview

The University Result Processing System (URPS) is designed to manage the academic result process through a centralized web application.

It covers the main stages of result processing, including marks entry, validation, result calculation, approval, publication and revaluation. The system also provides student and course management, academic reports and CSV export.

The project is implemented using Django and SQLite, without requiring Docker or Node.js.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application programming language |
| Django | Web framework and backend processing |
| SQLite | Database management |
| HTML | Page structure |
| CSS | Interface styling |
| JavaScript | Client-side interactions |
| Git & GitHub | Version control and source code hosting |
| Cloudflare Quick Tunnel | Temporary public access to the local application |
| GitHub Pages | Static project landing page |

---

## User Roles

### 1. Student
- View published semester results
- View subject-wise marks and grades
- Access academic performance details
- View SGPA and CGPA
- Print or save marksheets as PDF
- Submit revaluation requests
- Track revaluation status

### 2. Faculty
- Access assigned courses
- Enter and update student marks
- Validate marks within the permitted range
- View submitted marks
- Make corrections when permitted
- View subject-related analysis

### 3. Examination Controller
- Manage students, faculty and courses
- Review submitted marks
- Approve or send back results
- Publish approved results
- Manage revaluation requests
- Revise marks following approved revaluation
- Generate reports and statistics
- Export result data to CSV
- Maintain academic records and review audit logs

---

## Key Features

- Role-based authentication and access control
- Student, faculty and course management
- Marks entry with validation
- Marks correction tracking
- Automated total and grade calculation
- SGPA and CGPA calculation
- Pass/fail and backlog tracking
- Result approval and publication workflow
- Student result viewing
- Printable marksheets
- Revaluation request and processing
- Academic result reports
- Pass percentage and grade distribution
- Topper analysis
- CSV export
- Audit logging
- Login attempt restrictions and account lockout

---

## Result Processing Workflow

The system follows a structured result-processing workflow.

1. **Marks Entry** – Faculty enter internal and external marks for assigned courses.
2. **Validation** – The system checks marks against the permitted ranges and validation rules.
3. **Result Processing** – Total marks, grades, grade points, SGPA, CGPA and pass/fail status are calculated.
4. **Review** – The Examination Controller reviews the submitted results.
5. **Approval** – Results are approved or returned for correction.
6. **Publication** – Approved results are published for students.
7. **Revaluation** – Students can request revaluation during the permitted period, and the controller can process the request.

### Result Statuses

- Marks Pending
- Awaiting Approval
- Approved
- Sent Back / Rejected
- Published

Published results are locked from further direct marks editing.

---

## Demo Credentials

All demo accounts use the password:

`demo1234`

| Role | Login ID | Demo Details |
|---|---|---|
| Student | `TMSL-2023-001` | Semester 5 marks pending; previous published results available |
| Faculty | `FAC-001` | Computer Science courses |
| Faculty | `FAC-002` | MA, PH, CH, EE, ME and EC courses |
| Faculty | `FAC-003` | HU and OE courses |
| Controller | `EXAM-001` | Result approval, publication, management and reports |

The demo dataset also contains additional students, courses and semester results. Several semester 5 results are available for the approval and reporting workflow.

---

## Demonstration Workflow

To demonstrate the major system functionalities:

1. Log in as the student `TMSL-2023-001` and check the semester 5 result status.
2. Log in as faculty `FAC-001`.
3. Open Marks Entry and select the assigned courses.
4. Enter or update marks for the demo student.
5. Demonstrate marks validation by entering an invalid mark and observing the validation message.
6. Log in as the Examination Controller using `EXAM-001`.
7. Open Approvals and review the submitted result.
8. Approve and publish the result.
9. Log in as the student again and view the published marksheet.
10. Print or save the marksheet as PDF.
11. Submit a revaluation request as the student.
12. Process the revaluation request as the controller.
13. Open Reports and demonstrate result sheets, statistics, grade distribution, topper analysis and CSV export.
14. Demonstrate student and course management if required.

---

## SRS and DFD Coverage

The system implements the major processes described in the Software Requirements Specification and Data Flow Diagrams.

| DFD Process | Requirement Coverage | Implemented Functionality |
|---|---|---|
| 1.0 User Management | FR-1.1 to FR-1.7 | Authentication, role-based menus, session timeout, logout, password change, account lockout and account management |
| 2.0 Student and Course Management | FR-2.1 to FR-2.8 | Add, edit, delete, search, duplicate checks, confirmation messages and CSV student import |
| 3.0 Marks Entry | FR-3.1 to FR-3.7 | Assigned-course access, marks validation, all-or-nothing saving, correction logs and publication locking |
| 4.0 Result Processing | FR-4.1 to FR-4.8 | Missing marks validation, mark correction, total, grades, SGPA, CGPA, pass/fail, backlog, approval and publication |
| 5.0 Result Viewing and Revaluation | FR-5.1 to FR-5.9 | Published results, printable marksheets, revaluation requests, verification, revaluation window and status tracking |
| 6.0 Report Generation | FR-6.1 to FR-6.5 | Result sheets, academic statistics, CSV export, printing and subject analysis |

### Non-Functional Considerations

- Passwords are hashed using Django's password handling.
- Forms use CSRF protection.
- Pages enforce role-based access restrictions.
- Students can access only their own published results.
- CSV exports include spreadsheet formula neutralization.
- Marks entry, approvals, revaluation and account changes are recorded in audit logs.

---

## Installation and Local Setup

### Prerequisites

- Python 3.10 or newer
- Git

### 1. Clone the repository

```bash
git clone https://github.com/Sourasree-pramanik18110/urps-portal.git
cd urps-portal
```

### 2. Create a virtual environment

**Windows:**

```bash
python -m venv venv
venv\Scripts\activate
```

**Linux / macOS:**

```bash
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Apply database migrations

```bash
python manage.py migrate
```

### 5. Load demo data

```bash
python manage.py seed_demo
```

### 6. Start the Django development server

```bash
python manage.py runserver
```

Open the application in your browser:

http://127.0.0.1:8000

---

## Running the Automated Tests

The project includes automated tests covering important business rules and system workflows.

Run the tests using:

```bash
python manage.py test portal
```

### Test Coverage Areas

- Grade boundaries
- SGPA rounding
- Marks validation
- Result approval workflow
- Revaluation rules
- Report generation
- Role-based access
- Login lockout
- Account management

**Total automated tests: 59**

---

## Project Structure

```text
urps-portal/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
│
├── portal/
│   ├── models.py
│   ├── services.py
│   ├── views.py
│   ├── forms.py
│   ├── tests.py
│   ├── templates/
│   ├── static/
│   ├── curriculum.py
│   └── management/
│       └── commands/
│           └── seed_demo.py
│
├── index.html
├── manage.py
├── requirements.txt
└── README.md
```

### Important Files

| File | Description |
|---|---|
| `portal/models.py` | Database models for users, courses, marks, results, revaluation, notifications and audit logs |
| `portal/services.py` | Core business logic for grading, result processing, workflow, revaluation and reports |
| `portal/views.py` | Application views and role-based page functionality |
| `portal/forms.py` | Forms and validation logic |
| `portal/tests.py` | Automated system tests |
| `portal/curriculum.py` | Sample academic curriculum |
| `config/settings.py` | Django configuration and system settings |
| `index.html` | Static GitHub Pages landing page |
| `manage.py` | Django project management entry point |

---

## GitHub Pages

The repository also contains a static landing page (`index.html`) published through GitHub Pages.

GitHub Pages is used for the project overview and navigation. It does not run the Django backend or database.

The functional application is accessed through the Django server using Cloudflare Quick Tunnel during the live demonstration.

---

## Resetting the Demo Data

To reset the demo database and restore the original demo dataset:

```bash
python manage.py seed_demo --reset
```

This restores the demonstration data for the application.

---

## Configurable Settings

College-specific and academic configuration options are available in `config/settings.py`.

| Setting | Description |
|---|---|
| `GRADES` | Grade scale, minimum marks, grade letters and grade points |
| `PASS_POINT` | Minimum grade points required to pass |
| `MAX_INTERNAL` | Maximum internal marks |
| `MAX_EXTERNAL` | Maximum external marks |
| `REVAL_WINDOW_DAYS` | Default revaluation window |
| `MAX_LOGIN_ATTEMPTS` | Maximum permitted login attempts |
| `LOCKOUT_MINUTES` | Account lockout duration |

For production deployment, configure a secure `DJANGO_SECRET_KEY`, disable debug mode, configure allowed hosts, and replace demo credentials.

The Django administration interface is available at:

`/django-admin/`

Create an administrator account using:

```bash
python manage.py createsuperuser
```

---

## Limitations

- SQLite is used as the database for the prototype.
- A production deployment should use a suitable database such as PostgreSQL or MySQL.
- Marksheets and reports can be saved as PDF using the browser's Print dialog.
- Notifications are displayed within the portal; emails are not sent.
- Sample students, subjects and marks are for demonstration purposes and do not represent official academic results.
- The live demonstration link uses Cloudflare Quick Tunnel and is temporary.
- GitHub Pages hosts only the static project landing page; backend-dependent functionality requires the Django application to be running.

---

## Future Improvements

- Permanent application hosting
- Production database integration
- Email notification support
- Improved dashboard analytics
- Additional report formats
- Enhanced security and deployment configuration

---

## Repository

GitHub:  
https://github.com/Sourasree-pramanik18110/urps-portal

---

**University Result Processing System (URPS)**  
Academic Project Prototype — 2026
