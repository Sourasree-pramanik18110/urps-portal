"""All business rules of URPS live here so that views stay thin and tests are easy.

DFD mapping: marks entry (3.0), result processing 4.1-4.5, viewing and revaluation (5.0), reports (6.0).
"""
import csv
from collections import Counter
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from .models import AuditLog, Course, ExamSettings, MarkChange, Marks, Notification, Result, Revaluation, User

INCOMPLETE = "INCOMPLETE"
STATUS_LABELS = dict(Result.STATUSES, **{INCOMPLETE: "Marks pending"})
TWO = Decimal("0.01")


class ServiceError(Exception):
    """A rule was broken. The message is safe to show to the user."""


class MarksError(Exception):
    """Validation failed for one or more students. `errors` maps student pk -> message."""

    def __init__(self, errors):
        super().__init__("Some marks are invalid.")
        self.errors = errors


def audit(user, action, detail=""):
    AuditLog.objects.create(user=user, action=action, detail=detail[:300])


def notify(user, text):
    Notification.objects.create(user=user, text=text[:300])


# ---------------------------------------------------------------- grading (4.2, 4.3, 4.4)
def grade_for(total):
    for minimum, letter, point in settings.GRADES:
        if total >= minimum:
            return letter, point
    return settings.GRADES[-1][1], settings.GRADES[-1][2]


def _round2(value):
    return Decimal(value).quantize(TWO, rounding=ROUND_HALF_UP)


def semester_courses(semester):
    return list(Course.objects.filter(semester=semester).order_by("code"))


def missing_courses(student, semester):
    have = set(Marks.objects.filter(student=student, course__semester=semester).values_list("course_id", flat=True))
    return [c for c in semester_courses(semester) if c.id not in have]


def missing_report(semester):
    """FR-4.6: students of a semester who still lack marks, with the courses that are missing."""
    courses = semester_courses(semester)
    have = {}
    for sid, cid in Marks.objects.filter(course__semester=semester).values_list("student_id", "course_id"):
        have.setdefault(sid, set()).add(cid)
    rows, complete = [], 0
    for s in User.objects.filter(role=User.STUDENT, is_active=True, semester__gte=semester).order_by("username"):
        missing = [c for c in courses if c.id not in have.get(s.pk, set())]
        if missing:
            rows.append({"student": s, "missing": missing, "entered": len(courses) - len(missing)})
        else:
            complete += 1
    return {"courses": courses, "rows": rows, "complete": complete}


def compute(student, semester):
    """Total, grade, SGPA and Pass/Fail for a semester. Returns None if any marks are missing."""
    courses = semester_courses(semester)
    if not courses:
        return None
    marks = {m.course_id: m for m in Marks.objects.filter(student=student, course__in=courses)}
    rows = []
    for c in courses:
        m = marks.get(c.id)
        if m is None:
            return None
        letter, point = grade_for(m.cw + m.exam)
        rows.append({"course": c, "cw": m.cw, "exam": m.exam, "total": m.cw + m.exam, "grade": letter,
                     "point": point, "credits": c.credits, "passed": point >= settings.PASS_POINT})
    credits = sum(r["credits"] for r in rows)
    sgpa = _round2(Decimal(sum(r["point"] * r["credits"] for r in rows)) / credits)
    return {"semester": semester, "rows": rows, "credits": credits,
            "earned": sum(r["credits"] for r in rows if r["passed"]), "sgpa": sgpa,
            "result": "Pass" if all(r["passed"] for r in rows) else "Fail"}


def result_state(student, semester):
    rec = Result.objects.filter(student=student, semester=semester).first()
    if rec:
        return rec.status, rec.note, rec
    return INCOMPLETE, "", None


def published_semesters(student):
    return sorted(Result.objects.filter(student=student, status=Result.PUBLISHED).values_list("semester", flat=True))


def academic_summary(student):
    """CGPA, credits and backlog count across all published semesters."""
    points = credits = earned = backlogs = 0
    trend = []
    for sem in published_semesters(student):
        data = compute(student, sem)
        if not data:
            continue
        points += sum(r["point"] * r["credits"] for r in data["rows"])
        credits += data["credits"]
        earned += data["earned"]
        backlogs += sum(1 for r in data["rows"] if not r["passed"])
        trend.append({"semester": sem, "sgpa": data["sgpa"], "height": int(data["sgpa"] * 10)})
    cgpa = _round2(Decimal(points) / credits) if credits else None
    total_credits = sum(c.credits for c in Course.objects.filter(semester__lte=student.semester or 0))
    return {"cgpa": cgpa, "cgpa_percent": int(cgpa * 10) if cgpa else 0, "credits": credits, "earned": earned, "backlogs": backlogs, "trend": trend,
            "total_credits": total_credits, "percent": int(earned * 100 / total_credits) if total_credits else 0}


# ---------------------------------------------------------------- marks entry (3.0)
def eligible_students(course):
    return User.objects.filter(role=User.STUDENT, is_active=True, semester__gte=course.semester).order_by("username")


@transaction.atomic
def save_marks(user, course, rows, reason=""):
    """rows: {student_pk: (internal_text, external_text)}. All-or-nothing: if any row is invalid nothing is saved.
    Changing marks that were already saved needs a reason (FR-3.5), which is stored with the old and new values."""
    if user.role != User.FACULTY or course.faculty_id != user.id:
        raise PermissionDenied
    eligible = {s.pk: s for s in eligible_students(course)}
    published = set(Result.objects.filter(semester=course.semester, status=Result.PUBLISHED,
                                          student__in=eligible).values_list("student_id", flat=True))
    existing = {m.student_id: m for m in Marks.objects.filter(course=course)}
    errors, clean = {}, {}
    for pk, (cw_raw, exam_raw) in rows.items():
        cw_raw, exam_raw = (cw_raw or "").strip(), (exam_raw or "").strip()
        if pk not in eligible:
            errors[pk] = "This student is not enrolled for the course."
            continue
        if not cw_raw and not exam_raw:
            continue
        try:
            cw, exam = int(cw_raw), int(exam_raw)
        except ValueError:
            errors[pk] = "Enter whole numbers for both internal and external marks."
            continue
        if not 0 <= cw <= settings.MAX_INTERNAL:
            errors[pk] = f"Internal marks must be between 0 and {settings.MAX_INTERNAL}."
        elif not 0 <= exam <= settings.MAX_EXTERNAL:
            errors[pk] = f"External marks must be between 0 and {settings.MAX_EXTERNAL}."
        elif pk in published:
            errors[pk] = "Result is published, so marks are locked. Use revaluation."
        else:
            clean[pk] = (cw, exam)
    if errors:
        raise MarksError(errors)
    reason = (reason or "").strip()[:300]
    corrections = [pk for pk, (cw, exam) in clean.items()
                   if pk in existing and (existing[pk].cw, existing[pk].exam) != (cw, exam)]
    if corrections and not reason:
        raise ServiceError("Enter a reason for changing marks that were already saved.")
    saved = 0
    for pk, (cw, exam) in clean.items():
        old = existing.get(pk)
        if old and old.cw == cw and old.exam == exam:
            continue
        if old:
            MarkChange.objects.create(student=eligible[pk], course=course, old_cw=old.cw, old_exam=old.exam,
                                      new_cw=cw, new_exam=exam, reason=reason, changed_by=user)
        Marks.objects.update_or_create(student=eligible[pk], course=course,
                                       defaults={"cw": cw, "exam": exam, "entered_by": user})
        refresh(eligible[pk], course.semester)
        saved += 1
    if saved:
        extra = f", {len(corrections)} correction(s): {reason}" if corrections else ""
        audit(user, "marks_saved", f"{course.code}: {saved} student(s){extra}")
    return saved


def refresh(student, semester):
    """Once every course has marks the result goes to the Controller (or back to them after a change)."""
    if not semester_courses(semester) or missing_courses(student, semester):
        return
    rec, _ = Result.objects.get_or_create(student=student, semester=semester)
    if rec.status not in (Result.PENDING, Result.PUBLISHED):
        rec.status, rec.note = Result.PENDING, ""
        rec.save()


# ---------------------------------------------------------------- approval and publication (4.5)
@transaction.atomic
def decide_result(controller, student, semester, action, note=""):
    if controller.role != User.CONTROLLER:
        raise PermissionDenied
    rec = Result.objects.select_for_update().filter(student=student, semester=semester).first()
    if rec is None:
        raise ServiceError("This result is not ready yet. Some marks are missing.")
    note = (note or "").strip()[:300]
    if action in ("approve", "reject", "modify"):
        if rec.status != Result.PENDING:
            raise ServiceError("Only results that are awaiting approval can be approved, rejected or sent back.")
        if action != "approve" and not note:
            raise ServiceError("Enter a note explaining why.")
        rec.status = {"approve": Result.APPROVED, "reject": Result.REJECTED, "modify": Result.MODIFICATION}[action]
        rec.note = "" if action == "approve" else note
    elif action == "publish":
        if rec.status != Result.APPROVED:
            raise ServiceError("Only an approved result can be published.")
        rec.status, rec.note, rec.published_at = Result.PUBLISHED, "", timezone.now()
        notify(student, f"Your semester {semester} result has been published.")
    else:
        raise ServiceError("Unknown action.")
    rec.save()
    audit(controller, f"result_{action}", f"{student.username} sem {semester}")
    return rec


# ---------------------------------------------------------------- revaluation (5.6 - 5.10)
def reval_window_days():
    return ExamSettings.get().reval_window_days


def reval_deadline(result):
    return result.published_at + timedelta(days=reval_window_days()) if result and result.published_at else None


def reval_options(student):
    """Every course in the student's published results with whether a request can be made now."""
    options = []
    existing = {r.course_id: r for r in Revaluation.objects.filter(student=student)}
    for rec in Result.objects.filter(student=student, status=Result.PUBLISHED).order_by("-semester"):
        deadline, now = reval_deadline(rec), timezone.now()
        data = compute(student, rec.semester)
        if not data:
            continue
        for row in data["rows"]:
            req = existing.get(row["course"].id)
            open_now = bool(deadline and now <= deadline)
            options.append({"semester": rec.semester, "row": row, "request": req, "deadline": deadline,
                            "can_apply": open_now and req is None})
    return options


@transaction.atomic
def apply_revaluation(student, course, reason):
    if student.role != User.STUDENT:
        raise PermissionDenied
    reason = (reason or "").strip()[:300]
    if not reason:
        raise ServiceError("Enter a reason for the revaluation request.")
    rec = Result.objects.filter(student=student, semester=course.semester, status=Result.PUBLISHED).first()
    marks = Marks.objects.filter(student=student, course=course).first()
    if not rec or not marks:
        raise ServiceError("Revaluation is only possible for a course in a published result.")
    if timezone.now() > reval_deadline(rec):
        raise ServiceError(f"The {reval_window_days()}-day revaluation window for this result has closed.")
    if Revaluation.objects.filter(student=student, course=course).exists():
        raise ServiceError("You have already made a revaluation request for this course.")
    req = Revaluation.objects.create(student=student, course=course, reason=reason, old_exam=marks.exam)
    for c in User.objects.filter(role=User.CONTROLLER, is_active=True):
        notify(c, f"{student.username} requested revaluation of {course.code}.")
    audit(student, "reval_requested", f"{course.code}")
    return req


@transaction.atomic
def decide_revaluation(controller, req, action, new_exam=None, note=""):
    if controller.role != User.CONTROLLER:
        raise PermissionDenied
    req = Revaluation.objects.select_for_update().get(pk=req.pk)
    if req.status != Revaluation.REQUESTED:
        raise ServiceError("This request has already been decided.")
    note = (note or "").strip()[:300]
    if action == "accept":
        try:
            new_exam = int(new_exam)
        except (TypeError, ValueError):
            raise ServiceError("Enter the revised external marks.")
        if not 0 <= new_exam <= settings.MAX_EXTERNAL:
            raise ServiceError(f"External marks must be between 0 and {settings.MAX_EXTERNAL}.")
        marks = Marks.objects.get(student=req.student, course=req.course)
        marks.exam, marks.entered_by = new_exam, controller
        marks.save()   # the published result is recalculated from these marks
        req.status, req.new_exam = Revaluation.ACCEPTED, new_exam
        change = "unchanged" if new_exam == req.old_exam else f"changed from {req.old_exam} to {new_exam}"
        notify(req.student, f"Revaluation of {req.course.code} is complete. External marks {change}.")
    elif action == "reject":
        if not note:
            raise ServiceError("Enter a note explaining the rejection.")
        req.status = Revaluation.REJECTED
        notify(req.student, f"Your revaluation request for {req.course.code} was rejected: {note}")
    else:
        raise ServiceError("Unknown action.")
    req.decision_note, req.decided_by, req.decided_at = note, controller, timezone.now()
    req.save()
    audit(controller, f"reval_{action}", f"{req.student.username} {req.course.code}")
    return req


# ---------------------------------------------------------------- reports (6.0)
def _grade_distribution(rows):
    counts = Counter(r["grade"] for r in rows)
    return [(letter, counts.get(letter, 0)) for _, letter, _ in settings.GRADES]


def result_sheet(semester, department=""):
    results = Result.objects.filter(semester=semester, status=Result.PUBLISHED).select_related("student")
    if department:
        results = results.filter(student__department__iexact=department)
    sheet, all_rows = [], []
    for rec in results.order_by("student__username"):
        data = compute(rec.student, semester)
        if data:
            sheet.append({"student": rec.student, **data})
            all_rows.extend(data["rows"])
    total = len(sheet)
    passed = sum(1 for s in sheet if s["result"] == "Pass")
    ranked = sorted(sheet, key=lambda s: (-s["sgpa"], s["student"].username))
    stats = {"total": total, "passed": passed, "failed": total - passed,
             "pass_percent": _round2(Decimal(passed * 100) / total) if total else None,
             "average_sgpa": _round2(sum(s["sgpa"] for s in sheet) / total) if total else None,
             "toppers": ranked[:3], "grades": _grade_distribution(all_rows),
             "grade_max": max((n for _, n in _grade_distribution(all_rows)), default=1) or 1,
             "backlogs": sum(1 for r in all_rows if not r["passed"])}
    return sheet, stats


def subject_analysis(course):
    sids = Result.objects.filter(semester=course.semester, status=Result.PUBLISHED).values_list("student_id", flat=True)
    marks = list(Marks.objects.filter(course=course, student_id__in=sids))
    rows = [{"grade": grade_for(m.total)[0], "total": m.total, "passed": grade_for(m.total)[1] >= settings.PASS_POINT}
            for m in marks]
    n = len(rows)
    passed = sum(1 for r in rows if r["passed"])
    return {"course": course, "students": n, "passed": passed, "failed": n - passed,
            "pass_percent": _round2(Decimal(passed * 100) / n) if n else None,
            "average": _round2(Decimal(sum(r["total"] for r in rows)) / n) if n else None,
            "highest": max((r["total"] for r in rows), default=None),
            "lowest": min((r["total"] for r in rows), default=None), "grades": _grade_distribution(rows)}


def safe_csv(value):
    """Stop spreadsheet formula injection when a cell starts with = + - @."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def write_result_csv(response, semester, sheet):
    courses = semester_courses(semester)
    writer = csv.writer(response)
    writer.writerow(["Roll No", "Name", "Department", "Semester", *[c.code for c in courses],
                     "Credits", "Credits earned", "SGPA", "Result"])
    for s in sheet:
        by_code = {r["course"].code: f'{r["total"]} ({r["grade"]})' for r in s["rows"]}
        st = s["student"]
        writer.writerow([safe_csv(st.username), safe_csv(st.display_name), safe_csv(st.department), semester,
                         *[by_code.get(c.code, "") for c in courses], s["credits"], s["earned"], s["sgpa"], s["result"]])
