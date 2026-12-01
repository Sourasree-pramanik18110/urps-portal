
# University Result Processing System (URPS)

A web-based University Result Processing System designed to simplify academic result management. The system provides separate interfaces for students, faculty members, and the examination controller to manage marks, process results, publish academic records, and handle revaluation requests.

## Live Demo

**Live Application:** https://urps-portal.onrender.com

**GitHub Repository:** https://github.com/Sourasree-pramanik18110/urps-portal

The application is deployed using Render.

> This project is an academic prototype. All student records, subjects, and marks used for demonstration are sample data and are not official university results.

---

## Project Overview

The University Result Processing System (URPS) is developed to manage the university examination result process through a centralized web application.

Faculty members can enter and submit marks, the Examination Controller can review and approve submitted marks before publishing results, and students can view their published semester results and request revaluation when applicable.

The system aims to make result processing more organized, reduce manual effort, and provide role-based access to academic information.

---

## User Roles

### 1. Student
- View semester-wise results
- Check pending result status
- View subject-wise marks
- View grades and SGPA
- Print result/marksheet
- Request revaluation for eligible subjects
- Track revaluation status

### 2. Faculty
- Access faculty dashboard
- View assigned courses
- Enter internal and external marks
- Validate marks within the permitted range
- Submit marks for controller approval
- Review marks and related academic information

### 3. Examination Controller
- Review submitted marks
- Approve and publish results
- Manage students and faculty
- Manage courses and subjects
- Handle revaluation requests
- Review and update revaluation results
- Generate result reports
- View toppers and grade distribution
- Analyze pass percentages
- Export report data to CSV
- Manage system settings

---

## Features

- Role-based authentication and authorization
- Student, Faculty, and Examination Controller dashboards
- Student and faculty account management
- Course and subject management
- Internal and external marks entry
- Marks validation
- Result calculation and grade assignment
- SGPA calculation
- Controller approval workflow
- Result publishing
- Printable semester marksheets
- Revaluation request management
- Revaluation processing
- Result sheets and academic reports
- Pass percentage analysis
- Topper analysis
- Grade distribution reports
- CSV report export
- Login attempt protection and account lockout
- Responsive web interface

---

## Result Processing Workflow

1. Faculty members enter student marks for their assigned courses.
2. Marks are validated according to the permitted internal and external limits.
3. Faculty submit marks for review.
4. The Examination Controller reviews the submitted marks.
5. The Controller approves and publishes the results.
6. Students can view their published results.
7. Students may request revaluation during the permitted revaluation period.
8. The Examination Controller processes revaluation requests and updates the applicable records.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django | Web framework |
| SQLite | Database |
| HTML5 | Page structure |
| CSS3 | Styling and responsive design |
| JavaScript | Client-side functionality |
| Gunicorn | Production application server |
| WhiteNoise | Static file serving |
| Git | Version control |
| GitHub | Source code hosting |
| Render | Web application deployment |

---

## Demo Credentials

The application includes demonstration accounts for testing the different user roles.

| Role | User ID | Password |
|---|---|---|
| Student | `TMSL-2023-001` | `demo1234` |
| Faculty | `FAC-001` | `demo1234` |
| Examination Controller | `EXAM-001` | `demo1234` |

Additional sample accounts and academic records may be available in the seeded demonstration database.

---

## Demonstration Guide

### Student Workflow
1. Sign in using the student demo account.
2. View the student dashboard.
3. Check published and pending semesters.
4. Open subject-wise marks and grades.
5. View or print the marksheet.
6. Submit a revaluation request if eligible.

### Faculty Workflow
1. Sign in using the faculty demo account.
2. Open the faculty dashboard.
3. Select an assigned course.
4. Enter internal and external marks.
5. Review the marks.
6. Submit the marks for approval.

### Examination Controller Workflow
1. Sign in using the controller demo account.
2. Review pending marks submissions.
3. Approve the submitted marks.
4. Publish the results.
5. Review student result records.
6. Process revaluation requests.
7. Generate result reports and export report data.

---

## Installation and Local Setup

### Prerequisites

- Python 3.10 or later
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Sourasree-pramanik18110/urps-portal.git
cd urps-portal
```

### 2. Create a Virtual Environment

**Windows:**

```bash
python -m venv venv
venv\Scripts\activate
```

**Linux/macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Apply Database Migrations

```bash
python manage.py migrate
```

### 5. Load Demonstration Data

```bash
python manage.py seed_demo
```

### 6. Start the Development Server

```bash
python manage.py runserver
```

Open the application in your browser:

```text
http://127.0.0.1:8000/
```

---

## Automated Testing

The project includes automated tests covering important application functionality.

Run the tests using:

```bash
python manage.py test portal
```

The test suite covers areas including:

- Grade calculation
- SGPA calculation and rounding
- Marks validation
- Result processing
- Approval and publication workflow
- Revaluation processing
- Report generation
- Role-based permissions
- Login protection and account lockout
- Account management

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
│   ├── management/
│   │   └── commands/
│   │       └── seed_demo.py
│   ├── migrations/
│   ├── static/
│   │   └── portal/
│   │       ├── portal.js
│   │       └── style.css
│   ├── templates/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── services.py
│   ├── curriculum.py
│   ├── tests.py
│   └── urls.py
│
├── manage.py
├── requirements.txt
├── README.md
└── index.html
```

---

## Database

The project uses SQLite for storing application data, including user accounts, student records, academic courses, marks, results, and revaluation information.

SQLite is suitable for this academic prototype and demonstration environment.

---

## Deployment

The web application is hosted on Render.

**Deployment URL:** https://urps-portal.onrender.com

The application uses Django with Gunicorn for serving requests and WhiteNoise for static file handling.

The source code is maintained in GitHub, and the deployment is configured using the repository.

---

## Limitations

- The system uses sample academic records for demonstration.
- SQLite is used as the database.
- The application is intended as an academic prototype rather than a production university system.
- Email notifications are not integrated.
- The application does not connect to an official university database.
- Data availability may be affected by the hosting environment's storage configuration.

---

## Future Enhancements

- Integration with a production-grade database
- Email and notification integration
- Enhanced academic analytics
- Additional security enhancements
- Advanced data import and validation
- Improved backup and recovery mechanisms
- Integration with official university systems

---

## Academic Project

**Project Name:** University Result Processing System (URPS)

**Purpose:** Academic project and web application prototype for university result management.

**Live Application:** https://urps-portal.onrender.com

**Repository:** https://github.com/Sourasree-pramanik18110/urps-portal
