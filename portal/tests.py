from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import services
from .forms import CourseForm
from .models import Course, MarkChange, Marks, Result, Revaluation, User

FAST = override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
PW = "Str0ng-pass-99"


@FAST
class Base(TestCase):
    """Semester 1 has three courses (3, 4 and 2 credits). s1 is in semester 2, s2 in semester 1."""

    def setUp(self):
        mk = lambda u, role, **kw: User.objects.create_user(username=u, password=PW, role=role, first_name=u.title(),
                                                           email=f"{u.lower()}@x.edu", **kw)
        self.ctrl = mk("ctrl", User.CONTROLLER)
        self.f1, self.f2 = mk("f1", User.FACULTY), mk("f2", User.FACULTY)
        self.s1 = mk("s1", User.STUDENT, semester=2, department="Computing")
        self.s2 = mk("s2", User.STUDENT, semester=1, department="Computing")
        self.a1 = Course.objects.create(code="A101", title="Alpha", credits=3, semester=1, faculty=self.f1)
        self.a2 = Course.objects.create(code="A102", title="Beta", credits=4, semester=1, faculty=self.f1)
        self.b1 = Course.objects.create(code="B101", title="Gamma", credits=2, semester=1, faculty=self.f2)

    def enter(self, student, totals=(85, 72, 95)):
        """Enter marks for every semester-1 course so that total = cw + exam."""
        for course, total in zip((self.a1, self.a2, self.b1), totals):
            cw = min(40, total // 2)
            services.save_marks(course.faculty, course, {student.pk: (str(cw), str(total - cw))}, reason="test correction")

    def publish(self, student, sem=1, age_days=0):
        services.decide_result(self.ctrl, student, sem, "approve")
        services.decide_result(self.ctrl, student, sem, "publish")
        Result.objects.filter(student=student, semester=sem).update(published_at=timezone.now() - timedelta(days=age_days))

    def login(self, user):
        self.client.logout()
        self.assertTrue(self.client.login(username=user.username, password=PW))


class GradingTests(Base):
    def test_grade_boundaries(self):
        self.assertEqual(services.grade_for(100), ("O", 10))
        self.assertEqual(services.grade_for(90), ("O", 10))
        self.assertEqual(services.grade_for(89), ("A+", 9))
        self.assertEqual(services.grade_for(40), ("C", 5))
        self.assertEqual(services.grade_for(39), ("F", 0))
        self.assertEqual(services.grade_for(0), ("F", 0))

    def test_sgpa_is_credit_weighted_and_rounded_half_up(self):
        self.enter(self.s1)          # E9 x3, A8 x4, O10 x2 -> 79/9 = 8.777...
        data = services.compute(self.s1, 1)
        self.assertEqual(data["sgpa"], Decimal("8.78"))
        self.assertEqual((data["result"], data["earned"], data["credits"]), ("Pass", 9, 9))

    def test_failed_course_gives_fail_and_reduces_earned_credits(self):
        self.enter(self.s1, (85, 30, 95))
        data = services.compute(self.s1, 1)
        self.assertEqual(data["result"], "Fail")
        self.assertEqual(data["earned"], 5)

    def test_compute_returns_none_when_marks_missing(self):
        services.save_marks(self.f1, self.a1, {self.s1.pk: ("30", "50")})
        self.assertIsNone(services.compute(self.s1, 1))
        self.assertEqual([c.code for c in services.missing_courses(self.s1, 1)], ["A102", "B101"])

    def test_cgpa_over_published_semesters(self):
        self.enter(self.s1)
        self.publish(self.s1)
        self.assertEqual(services.academic_summary(self.s1)["cgpa"], Decimal("8.78"))
        self.assertEqual(services.academic_summary(self.s1)["backlogs"], 0)


class MarksEntryTests(Base):
    def test_valid_marks_saved(self):
        self.assertEqual(services.save_marks(self.f1, self.a1, {self.s1.pk: ("30", "50")}), 1)
        self.assertEqual(Marks.objects.get(student=self.s1, course=self.a1).total, 80)

    def test_range_and_format_validation_saves_nothing(self):
        for bad in [("41", "10"), ("10", "61"), ("-1", "10"), ("abc", "10"), ("10", "")]:
            with self.assertRaises(services.MarksError, msg=bad):
                services.save_marks(self.f1, self.a1, {self.s1.pk: bad, self.s2.pk: ("20", "30")})
        self.assertEqual(Marks.objects.count(), 0)

    def test_blank_rows_are_skipped(self):
        self.assertEqual(services.save_marks(self.f1, self.a1, {self.s1.pk: ("", ""), self.s2.pk: ("", "")}), 0)

    def test_faculty_cannot_enter_marks_for_another_teachers_course(self):
        with self.assertRaises(PermissionDenied):
            services.save_marks(self.f2, self.a1, {self.s1.pk: ("30", "50")})

    def test_student_not_enrolled_is_rejected(self):
        c2 = Course.objects.create(code="C201", title="Delta", credits=3, semester=2, faculty=self.f1)
        with self.assertRaises(services.MarksError):
            services.save_marks(self.f1, c2, {self.s2.pk: ("30", "50")})   # s2 is only in semester 1

    def test_marks_locked_after_publish(self):
        self.enter(self.s1)
        self.publish(self.s1)
        with self.assertRaises(services.MarksError):
            services.save_marks(self.f1, self.a1, {self.s1.pk: ("39", "59")})


class WorkflowTests(Base):
    def test_result_goes_to_controller_only_when_complete(self):
        services.save_marks(self.f1, self.a1, {self.s1.pk: ("30", "50")})
        self.assertFalse(Result.objects.filter(student=self.s1).exists())
        self.enter(self.s1)
        self.assertEqual(Result.objects.get(student=self.s1).status, Result.PENDING)

    def test_approve_then_publish_notifies_student(self):
        self.enter(self.s1)
        services.decide_result(self.ctrl, self.s1, 1, "approve")
        rec = services.decide_result(self.ctrl, self.s1, 1, "publish")
        self.assertEqual(rec.status, Result.PUBLISHED)
        self.assertIsNotNone(rec.published_at)
        self.assertTrue(self.s1.notifications.filter(text__icontains="published").exists())

    def test_cannot_publish_before_approval(self):
        self.enter(self.s1)
        with self.assertRaises(services.ServiceError):
            services.decide_result(self.ctrl, self.s1, 1, "publish")

    def test_reject_and_send_back_need_a_note(self):
        self.enter(self.s1)
        for action in ("reject", "modify"):
            with self.assertRaises(services.ServiceError):
                services.decide_result(self.ctrl, self.s1, 1, action, "  ")

    def test_editing_marks_after_send_back_returns_result_to_controller(self):
        self.enter(self.s1)
        services.decide_result(self.ctrl, self.s1, 1, "modify", "Check A101")
        services.save_marks(self.f1, self.a1, {self.s1.pk: ("35", "55")}, reason="Rechecked script")
        self.assertEqual(Result.objects.get(student=self.s1).status, Result.PENDING)

    def test_editing_marks_after_approval_needs_reapproval(self):
        self.enter(self.s1)
        services.decide_result(self.ctrl, self.s1, 1, "approve")
        services.save_marks(self.f1, self.a1, {self.s1.pk: ("35", "55")}, reason="Rechecked script")
        self.assertEqual(Result.objects.get(student=self.s1).status, Result.PENDING)

    def test_non_controller_cannot_decide(self):
        self.enter(self.s1)
        with self.assertRaises(PermissionDenied):
            services.decide_result(self.f1, self.s1, 1, "approve")


class RevaluationTests(Base):
    def setUp(self):
        super().setUp()
        self.enter(self.s1)
        self.publish(self.s1)

    def test_apply_within_window(self):
        req = services.apply_revaluation(self.s1, self.a2, "Marked wrongly")
        self.assertEqual((req.status, req.old_exam), (Revaluation.REQUESTED, Marks.objects.get(student=self.s1, course=self.a2).exam))
        self.assertTrue(self.ctrl.notifications.exists())

    def test_one_request_per_course(self):
        services.apply_revaluation(self.s1, self.a2, "Marked wrongly")
        with self.assertRaises(services.ServiceError):
            services.apply_revaluation(self.s1, self.a2, "Again")

    def test_window_closes(self):
        Result.objects.filter(student=self.s1).update(published_at=timezone.now() - timedelta(days=8))
        with self.assertRaises(services.ServiceError):
            services.apply_revaluation(self.s1, self.a2, "Too late")

    def test_unpublished_result_cannot_be_revalued(self):
        self.enter(self.s2)
        with self.assertRaises(services.ServiceError):
            services.apply_revaluation(self.s2, self.a1, "Not published yet")

    def test_reason_required(self):
        with self.assertRaises(services.ServiceError):
            services.apply_revaluation(self.s1, self.a2, "   ")

    def test_accept_updates_marks_and_sgpa(self):
        before = services.compute(self.s1, 1)["sgpa"]
        req = services.apply_revaluation(self.s1, self.a2, "Marked wrongly")   # A102 total 72 (external 36)
        services.decide_revaluation(self.ctrl, req, "accept", new_exam=54)     # total becomes 90 -> O
        after = services.compute(self.s1, 1)
        self.assertGreater(after["sgpa"], before)
        self.assertEqual(Marks.objects.get(student=self.s1, course=self.a2).exam, 54)
        self.assertEqual(Result.objects.get(student=self.s1).status, Result.PUBLISHED)
        self.assertTrue(self.s1.notifications.filter(text__icontains="Revaluation of A102").exists())

    def test_accept_needs_valid_marks_and_reject_needs_note(self):
        req = services.apply_revaluation(self.s1, self.a2, "Marked wrongly")
        for bad in (None, "x", 61, -1):
            with self.assertRaises(services.ServiceError):
                services.decide_revaluation(self.ctrl, req, "accept", new_exam=bad)
        with self.assertRaises(services.ServiceError):
            services.decide_revaluation(self.ctrl, req, "reject", note="")
        services.decide_revaluation(self.ctrl, req, "reject", note="Script re-checked, no error")
        with self.assertRaises(services.ServiceError):
            services.decide_revaluation(self.ctrl, req, "accept", new_exam=50)   # already decided

    def test_student_cannot_decide(self):
        req = services.apply_revaluation(self.s1, self.a2, "Marked wrongly")
        with self.assertRaises(PermissionDenied):
            services.decide_revaluation(self.s1, req, "accept", new_exam=50)


class ReportTests(Base):
    def setUp(self):
        super().setUp()
        self.enter(self.s1, (85, 72, 95))
        self.enter(self.s2, (85, 30, 95))
        self.publish(self.s1)
        self.publish(self.s2)

    def test_result_sheet_statistics(self):
        sheet, stats = services.result_sheet(1)
        self.assertEqual((stats["total"], stats["passed"], stats["failed"], stats["backlogs"]), (2, 1, 1, 1))
        self.assertEqual(stats["pass_percent"], Decimal("50.00"))
        self.assertEqual(stats["toppers"][0]["student"], self.s1)
        self.assertEqual(dict(stats["grades"])["F"], 1)

    def test_department_filter(self):
        self.assertEqual(services.result_sheet(1, "Nowhere")[1]["total"], 0)

    def test_subject_analysis(self):
        data = services.subject_analysis(self.a2)
        self.assertEqual((data["students"], data["passed"], data["failed"]), (2, 1, 1))
        self.assertEqual((data["highest"], data["lowest"]), (72, 30))

    def test_only_published_results_are_included(self):
        s3 = User.objects.create_user("s3", password=PW, role=User.STUDENT, semester=1)
        self.enter(s3)                                   # pending, not published
        self.assertEqual(services.result_sheet(1)[1]["total"], 2)

    def test_csv_export_and_formula_injection(self):
        self.login(self.ctrl)
        r = self.client.get(reverse("controller_reports_csv"), {"semester": 1})
        self.assertEqual(r.status_code, 200)
        text = r.content.decode()
        self.assertIn("Roll No,Name,Department,Semester,A101,A102,B101", text)
        self.assertIn("s1", text)
        self.assertEqual(services.safe_csv("=HYPERLINK(1)"), "'=HYPERLINK(1)")
        self.assertEqual(services.safe_csv("Plain"), "Plain")


class AccessTests(Base):
    def test_anonymous_redirected_to_login(self):
        for name in ("student_dashboard", "faculty_marks", "controller_dashboard", "notifications"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn("/login/", r["Location"])

    def test_roles_are_separated(self):
        self.login(self.s1)
        self.assertEqual(self.client.get(reverse("controller_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("faculty_marks")).status_code, 403)
        self.login(self.f1)
        self.assertEqual(self.client.get(reverse("student_results")).status_code, 403)
        self.assertEqual(self.client.get(reverse("controller_people")).status_code, 403)
        self.login(self.ctrl)
        self.assertEqual(self.client.get(reverse("student_results")).status_code, 403)

    def test_student_sees_only_published_result(self):
        self.enter(self.s1)
        self.login(self.s1)
        page = self.client.get(reverse("student_results"), {"semester": 1}).content.decode()
        self.assertIn("Result not available", page)
        self.assertNotIn("Alpha", page)
        self.assertNotIn("8.78", page)
        self.publish(self.s1)
        page = self.client.get(reverse("student_results"), {"semester": 1}).content.decode()
        self.assertIn("Alpha", page)
        self.assertIn("8.78", page)

    def test_faculty_sees_only_own_course(self):
        self.login(self.f2)
        page = self.client.get(reverse("faculty_marks"), {"course": self.a1.pk}).content.decode()
        self.assertNotIn("Save marks", page)

    def test_faculty_marks_form_saves_and_reports_errors(self):
        self.login(self.f1)
        url = reverse("faculty_marks") + f"?course={self.a1.pk}"
        r = self.client.post(url, {"course": self.a1.pk, f"cw_{self.s1.pk}": "99", f"exam_{self.s1.pk}": "10"})
        self.assertContains(r, "Internal marks must be between 0 and 40")
        self.assertEqual(Marks.objects.count(), 0)
        r = self.client.post(url, {"course": self.a1.pk, f"cw_{self.s1.pk}": "30", f"exam_{self.s1.pk}": "50"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Marks.objects.get(student=self.s1, course=self.a1).total, 80)

    def test_post_requires_csrf_token(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True)
        c.login(username="ctrl", password=PW)
        self.assertEqual(c.post(reverse("controller_person_delete", args=[self.s1.pk])).status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.s1.pk).exists())


class LoginTests(Base):
    def test_login_by_id_or_email_case_insensitive(self):
        for ident in ("S1", "s1@x.edu", "S1@X.EDU"):
            self.client.logout()
            r = self.client.post(reverse("login"), {"identity": ident, "password": PW})
            self.assertRedirects(r, reverse("home"), fetch_redirect_response=False)

    def test_account_locks_after_five_wrong_passwords(self):
        for _ in range(5):
            self.client.post(reverse("login"), {"identity": "s1", "password": "wrong"})
        r = self.client.post(reverse("login"), {"identity": "s1", "password": PW})
        self.assertContains(r, "locked")
        self.assertNotIn("_auth_user_id", self.client.session)
        User.objects.filter(pk=self.s1.pk).update(locked_until=timezone.now() - timedelta(minutes=1))
        r = self.client.post(reverse("login"), {"identity": "s1", "password": PW})
        self.assertEqual(r.status_code, 302)

    def test_open_redirect_is_blocked(self):
        r = self.client.post(reverse("login") + "?next=https://evil.example/", {"identity": "s1", "password": PW})
        self.assertEqual(r["Location"], reverse("home"))

    def test_logout_needs_post(self):
        self.login(self.s1)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertEqual(self.client.post(reverse("logout")).status_code, 302)

    def test_session_expires_after_fifteen_minutes(self):
        from django.conf import settings
        self.assertEqual(settings.SESSION_COOKIE_AGE, 900)

    def test_signup_creates_student_only(self):
        r = self.client.post(reverse("signup"), {"username": "NEW-1", "full_name": "New Kid", "email": "new@x.edu",
                                                 "programme": "B.Tech", "department": "Computing", "semester": "2",
                                                 "password1": PW, "password2": PW, "role": "controller"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(User.objects.get(username="NEW-1").role, User.STUDENT)


class ManagementTests(Base):
    def setUp(self):
        super().setUp()
        self.login(self.ctrl)

    def person(self, **over):
        data = {"username": "N-1", "full_name": "Nina", "email": "nina@x.edu", "role": "student", "department": "Computing",
                "programme": "B.Tech", "semester": "3", "phone": "", "is_active": "on", "password": PW}
        data.update(over)
        return data

    def test_create_edit_delete_student(self):
        r = self.client.post(reverse("controller_person"), self.person())
        self.assertEqual(r.status_code, 302)
        u = User.objects.get(username="N-1")
        self.assertTrue(u.check_password(PW))
        self.client.post(reverse("controller_person", args=[u.pk]), self.person(full_name="Nina B", password=""))
        u.refresh_from_db()
        self.assertEqual(u.first_name, "Nina B")
        self.assertTrue(u.check_password(PW))              # blank password keeps the old one
        self.client.post(reverse("controller_person_delete", args=[u.pk]))
        self.assertFalse(User.objects.filter(pk=u.pk).exists())

    def test_duplicate_id_and_weak_password_rejected(self):
        self.assertContains(self.client.post(reverse("controller_person"), self.person(username="S1")), "already exists")
        self.assertContains(self.client.post(reverse("controller_person"), self.person(password="12345678")), "password")

    def test_student_needs_semester(self):
        self.assertContains(self.client.post(reverse("controller_person"), self.person(semester="")), "Choose the student")

    def test_controller_cannot_delete_or_deactivate_self(self):
        self.client.post(reverse("controller_person_delete", args=[self.ctrl.pk]))
        self.assertTrue(User.objects.filter(pk=self.ctrl.pk).exists())

    def test_csv_import(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        csv_text = "student_id,name,email,semester,department\nI-1,Ira,ira@x.edu,2,Computing\nI-2,Bad,bad@x.edu,9,Computing\nS1,Dup,dup@x.edu,2,Computing\n"
        r = self.client.post(reverse("controller_import"), {"file": SimpleUploadedFile("s.csv", csv_text.encode())})
        self.assertContains(r, "1 student(s) created")
        self.assertTrue(User.objects.get(username="I-1").check_password("Welcome@123"))
        self.assertFalse(User.objects.filter(username="I-2").exists())
        self.assertContains(r, "Line 3")
        self.assertContains(r, "Line 4")

    def test_csv_import_rejects_wrong_header(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        r = self.client.post(reverse("controller_import"), {"file": SimpleUploadedFile("s.csv", b"a,b\n1,2\n")})
        self.assertContains(r, "must contain at least")

    def test_course_crud_and_locking(self):
        form = CourseForm({"code": "n201", "title": "New", "credits": 3, "semester": 2, "department": "Computing", "faculty": self.f1.pk})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().code, "N201")
        # semester 1 gets published -> its course list is locked
        self.enter(self.s1)
        self.publish(self.s1)
        late = CourseForm({"code": "L101", "title": "Late", "credits": 3, "semester": 1, "department": "", "faculty": ""})
        self.assertFalse(late.is_valid())
        edit = CourseForm({"code": "A101", "title": "Alpha", "credits": 5, "semester": 1, "department": "", "faculty": self.f1.pk}, instance=self.a1)
        self.assertFalse(edit.is_valid())
        rename = CourseForm({"code": "A101", "title": "Alpha Renamed", "credits": 3, "semester": 1, "department": "", "faculty": self.f2.pk}, instance=self.a1)
        self.assertTrue(rename.is_valid(), rename.errors)

    def test_course_with_marks_cannot_be_deleted(self):
        self.enter(self.s1)
        self.client.post(reverse("controller_course_delete", args=[self.a1.pk]))
        self.assertTrue(Course.objects.filter(pk=self.a1.pk).exists())

    def test_every_controller_page_renders(self):
        self.enter(self.s1)
        for name, args in [("controller_dashboard", []), ("controller_approvals", []), ("controller_revaluation", []),
                           ("controller_people", []), ("controller_person", []), ("controller_import", []),
                           ("controller_courses", []), ("controller_course", []), ("controller_reports", []),
                           ("analysis", []), ("notifications", []), ("profile", []), ("password_change", []),
                           ("controller_review", [self.s1.pk, 1])]:
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200, name)

    def test_every_student_and_faculty_page_renders(self):
        self.enter(self.s1)
        self.publish(self.s1)
        self.login(self.s1)
        for name in ("student_dashboard", "student_results", "student_planner", "student_revaluation", "notifications", "profile"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.login(self.f1)
        for name in ("faculty_dashboard", "faculty_marks", "analysis"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)


class CorrectionAndSettingsTests(Base):
    def test_correction_needs_reason_and_is_logged(self):
        services.save_marks(self.f1, self.a1, {self.s1.pk: ("30", "50")})
        with self.assertRaises(services.ServiceError):
            services.save_marks(self.f1, self.a1, {self.s1.pk: ("31", "50")})
        self.assertEqual(Marks.objects.get(student=self.s1, course=self.a1).cw, 30)
        self.assertEqual(MarkChange.objects.count(), 0)
        services.save_marks(self.f1, self.a1, {self.s1.pk: ("31", "52")}, reason="Totalling error")
        ch = MarkChange.objects.get()
        self.assertEqual((ch.old_cw, ch.old_exam, ch.new_cw, ch.new_exam, ch.reason), (30, 50, 31, 52, "Totalling error"))

    def test_first_entry_and_unchanged_resubmit_need_no_reason(self):
        self.assertEqual(services.save_marks(self.f1, self.a1, {self.s1.pk: ("30", "50")}), 1)
        self.assertEqual(services.save_marks(self.f1, self.a1, {self.s1.pk: ("30", "50")}), 0)
        self.assertEqual(MarkChange.objects.count(), 0)

    def test_missing_report_lists_only_incomplete_students(self):
        self.enter(self.s2)
        services.save_marks(self.f1, self.a1, {self.s1.pk: ("30", "50")})
        rep = services.missing_report(1)
        self.assertEqual([r["student"] for r in rep["rows"]], [self.s1])
        self.assertEqual({c.code for c in rep["rows"][0]["missing"]}, {"A102", "B101"})
        self.assertEqual(rep["complete"], 1)

    def test_controller_changes_window_and_students_follow_it(self):
        self.enter(self.s1)
        self.publish(self.s1, age_days=8)
        with self.assertRaises(services.ServiceError):
            services.apply_revaluation(self.s1, self.a2, "Late")
        self.login(self.ctrl)
        resp = self.client.post("/controller/settings/", {"reval_window_days": 10})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(services.reval_window_days(), 10)
        self.assertTrue(services.apply_revaluation(self.s1, self.a2, "Now open"))

    def test_window_value_is_validated(self):
        self.login(self.ctrl)
        for bad in ("0", "61", "x"):
            self.client.post("/controller/settings/", {"reval_window_days": bad})
        self.assertEqual(services.reval_window_days(), 7)

    def test_settings_and_missing_pages_are_controller_only(self):
        for url in ("/controller/settings/", "/controller/missing/"):
            self.login(self.f1)
            self.assertNotEqual(self.client.get(url).status_code, 200)
            self.login(self.ctrl)
            self.assertEqual(self.client.get(url).status_code, 200)
