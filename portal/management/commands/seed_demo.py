"""python manage.py seed_demo [--reset]  ->  demo curriculum, accounts and a half-finished workflow."""
import hashlib
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from portal import services
from portal.curriculum import CURRICULUM
from portal.models import AuditLog, Course, Marks, Result, Revaluation, User

PASSWORD = "demo1234"
FACULTY = [("FAC-001", "Dr. Mira Sen", ["CS"]), ("FAC-002", "Prof. Arun Das", ["MA", "PH", "CH", "EE", "ME", "EC"]),
           ("FAC-003", "Prof. Neel Shah", ["HU", "OE"])]
STUDENTS = [("TMSL-2023-001", "Aarav Sen", "Computing", 5), ("TMSL-2023-002", "Ishita Roy", "Computing", 5),
            ("TMSL-2023-003", "Rohan Mukherjee", "Computing", 5), ("TMSL-2023-004", "Sneha Ghosh", "Computing", 5),
            ("TMSL-2023-005", "Kabir Dutta", "Computing", 5), ("TMSL-2023-006", "Diya Chatterjee", "Electronics", 5),
            ("TMSL-2023-007", "Arjun Bose", "Computing", 5), ("TMSL-2023-008", "Meera Nandi", "Electronics", 5),
            ("TMSL-2023-009", "Vikram Saha", "Computing", 5), ("TMSL-2024-010", "Pooja Das", "Computing", 3),
            ("TMSL-2024-011", "Rahul Sarkar", "Electronics", 3), ("TMSL-2024-012", "Tanvi Paul", "Computing", 3)]
# (student, course) -> (internal, external): a few failing marks so reports show backlogs
FORCED = {("TMSL-2023-004", "MA101"): (15, 12), ("TMSL-2023-007", "CS302"): (18, 15), ("TMSL-2023-004", "CS403"): (14, 18)}


def marks_for(sid, code):
    if (sid, code) in FORCED:
        return FORCED[(sid, code)]
    h = hashlib.sha256((sid + code).encode()).digest()
    return round(20 + h[0] / 255 * 19), round(28 + h[1] / 255 * 31)


class Command(BaseCommand):
    help = "Create demo curriculum, accounts and sample results (password for all accounts: demo1234)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="delete previous demo data first")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            User.objects.filter(username__regex=r"^(TMSL|FAC|EXAM)-").delete()
            Course.objects.all().delete()
            AuditLog.objects.all().delete()
        elif User.objects.filter(username="EXAM-001").exists():
            self.stdout.write("Demo data already exists. Use --reset to rebuild it.")
            return

        controller = self.user("EXAM-001", "Dr. Kavita Rao", User.CONTROLLER, "Examinations")
        faculty = {code: self.user(code, name, User.FACULTY, "Computing") for code, name, _ in FACULTY}
        owner = {p: faculty[code] for code, _, prefixes in FACULTY for p in prefixes}
        courses = {}
        for sem, rows in CURRICULUM.items():
            for code, title, credits in rows:
                courses[code] = Course.objects.create(code=code, title=title, credits=credits, semester=sem,
                                                      department="Computing", faculty=owner[code[:2]])
        students = {}
        for sid, name, dept, sem in STUDENTS:
            u = self.user(sid, name, User.STUDENT, dept)
            u.semester, u.programme = sem, "B.Tech " + ("Computer Science" if dept == "Computing" else "Electronics")
            u.save()
            students[sid] = u

        now = timezone.now()
        published_age = {1: 70, 2: 50, 3: 20, 4: 1}     # days ago; semester 4 is still inside the revaluation window
        for sid, user in students.items():
            for sem in range(1, user.semester):
                for c in (c for c in courses.values() if c.semester == sem):
                    cw, ex = marks_for(sid, c.code)
                    Marks.objects.create(student=user, course=c, cw=cw, exam=ex, entered_by=c.faculty)
                Result.objects.create(student=user, semester=sem, status=Result.PUBLISHED,
                                      published_at=now - timedelta(days=published_age.get(sem, 30)))
        # Semester 5: five students are complete (waiting for the Controller), one is partial, the rest empty.
        for sid in ("TMSL-2023-002", "TMSL-2023-003", "TMSL-2023-004", "TMSL-2023-005", "TMSL-2023-006"):
            for c in (c for c in courses.values() if c.semester == 5):
                cw, ex = marks_for(sid, c.code)
                Marks.objects.create(student=students[sid], course=c, cw=cw, exam=ex, entered_by=c.faculty)
            services.refresh(students[sid], 5)
        for code in ("CS401", "CS402"):
            cw, ex = marks_for("TMSL-2023-007", code)
            Marks.objects.create(student=students["TMSL-2023-007"], course=courses[code], cw=cw, exam=ex, entered_by=courses[code].faculty)
        # Revaluation examples: one waiting for the Controller, one already accepted.
        Revaluation.objects.create(student=students["TMSL-2023-003"], course=courses["CS302"],
                                   reason="Question 4 of the paper seems to be marked incorrectly.",
                                   old_exam=Marks.objects.get(student=students["TMSL-2023-003"], course=courses["CS302"]).exam)
        done = Marks.objects.get(student=students["TMSL-2023-005"], course=courses["CS303"])
        old = done.exam
        done.exam = min(60, old + 4)
        done.save()
        Revaluation.objects.create(student=students["TMSL-2023-005"], course=courses["CS303"], reason="Totalling error suspected.",
                                   status=Revaluation.ACCEPTED, old_exam=old, new_exam=done.exam, decided_by=controller,
                                   decided_at=now, decision_note="")
        services.notify(students["TMSL-2023-001"], "Your semester 4 result has been published.")
        services.notify(controller, "5 results are waiting for your approval.")
        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(courses)} courses, {len(students)} students, {len(faculty)} faculty, 1 controller. Password for all: {PASSWORD}"))

    @staticmethod
    def user(username, name, role, department):
        return User.objects.create_user(username=username, password=PASSWORD, first_name=name, role=role,
                                        email=username.lower() + "@example.edu", department=department)
