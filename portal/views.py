import csv
import io
from datetime import timedelta
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordChangeView
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import services
from .forms import CourseForm, PersonForm, ProfileForm, SettingsForm, SignupForm
from .models import AuditLog, Course, ExamSettings, MarkChange, Marks, Notification, Result, Revaluation, User

SEMESTERS = range(1, 9)


def forbidden(request, exception=None):
    return render(request, "portal/403.html", status=403)


def role_required(*roles):
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


def _int(value, default=None, low=1, high=8):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if low <= number <= high else default


HOME = {"student": "student_dashboard", "faculty": "faculty_dashboard", "controller": "controller_dashboard"}


# ======================================================================= accounts (1.0)
def home(request):
    if not request.user.is_authenticated:
        return redirect("login")
    return redirect(HOME[request.user.role])


def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    error = ""
    if request.method == "POST":
        identity, password = request.POST.get("identity", "").strip(), request.POST.get("password", "")
        user = User.objects.filter(Q(username__iexact=identity) | Q(email__iexact=identity)).first() if identity else None
        now = timezone.now()
        if user and user.locked_until and user.locked_until > now:
            error = f"This account is locked for {settings.LOCKOUT_MINUTES} minutes after too many wrong passwords."
        else:
            found = authenticate(request, username=identity, password=password)
            if found:
                found.failed_attempts, found.locked_until = 0, None
                found.save(update_fields=["failed_attempts", "locked_until"])
                login(request, found)
                nxt = request.POST.get("next") or request.GET.get("next", "")
                if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
                    return redirect(nxt)
                return redirect("home")
            error = "ID, email or password is incorrect."
            if user:
                user.failed_attempts += 1
                if user.failed_attempts >= settings.MAX_LOGIN_ATTEMPTS:
                    user.failed_attempts = 0
                    user.locked_until = now + timedelta(minutes=settings.LOCKOUT_MINUTES)
                    error = f"Too many wrong passwords. The account is locked for {settings.LOCKOUT_MINUTES} minutes."
                user.save(update_fields=["failed_attempts", "locked_until"])
    return render(request, "portal/login.html", {"error": error, "identity": request.POST.get("identity", ""),
                                                 "next": request.GET.get("next", "")})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        services.audit(user, "signup", user.username)
        login(request, user, backend="portal.backends.IdentityBackend")
        messages.success(request, "Your account is ready.")
        return redirect("home")
    return render(request, "portal/signup.html", {"form": form})


class PortalPasswordChange(PasswordChangeView):
    template_name = "portal/password_change.html"
    success_url = reverse_lazy("profile")

    def form_valid(self, form):
        messages.success(self.request, "Your password has been changed.")
        services.audit(self.request.user, "password_changed")
        return super().form_valid(form)


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("profile")
    return render(request, "portal/profile.html", {"form": form})


@login_required
def notifications(request):
    if request.method == "POST":
        qs = Notification.objects.filter(user=request.user)
        if request.POST.get("all"):
            qs.update(read=True)
        else:
            item = qs.filter(pk=_int(request.POST.get("id"), 0, 1, 10 ** 9)).first()
            if item:
                item.read = not item.read
                item.save(update_fields=["read"])
        return redirect("notifications")
    unread_only = request.GET.get("unread") == "1"
    items = Notification.objects.filter(user=request.user)
    if unread_only:
        items = items.filter(read=False)
    return render(request, "portal/notifications.html", {"items": items[:100], "unread_only": unread_only})


# ======================================================================= student (5.0)
@role_required("student")
def student_dashboard(request):
    summary = services.academic_summary(request.user)
    semesters = []
    for n in range(1, (request.user.semester or 1) + 1):
        status, _, _ = services.result_state(request.user, n)
        semesters.append({"n": n, "status": status, "label": services.STATUS_LABELS[status]
                          if status == "PUBLISHED" or status == services.INCOMPLETE else "Under review"})
    return render(request, "portal/student/dashboard.html", {"summary": summary, "semesters": semesters})


@role_required("student")
def student_results(request):
    published = services.published_semesters(request.user)
    sem = _int(request.GET.get("semester"), (published[-1] if published else request.user.semester) or 1)
    status, note, rec = services.result_state(request.user, sem)
    ctx = {"sem": sem, "semesters": SEMESTERS, "status": status, "available": False, "grade_scale": settings.GRADES}
    if status == Result.PUBLISHED:
        data = services.compute(request.user, sem)
        ctx.update(available=bool(data), data=data, deadline=services.reval_deadline(rec),
                   can_reval=bool(rec and timezone.now() <= services.reval_deadline(rec)))
    elif status == services.INCOMPLETE:
        ctx["missing"] = services.missing_courses(request.user, sem)
    return render(request, "portal/student/results.html", ctx)


@role_required("student")
def student_planner(request):
    grades = [[letter, point] for _, letter, point in settings.GRADES]
    return render(request, "portal/student/planner.html", {"summary": services.academic_summary(request.user), "grades": grades})


@role_required("student")
def student_revaluation(request):
    if request.method == "POST":
        course = get_object_or_404(Course, pk=_int(request.POST.get("course"), 0, 1, 10 ** 9))
        try:
            services.apply_revaluation(request.user, course, request.POST.get("reason"))
            messages.success(request, f"Revaluation requested for {course.code}. You will be notified of the decision.")
        except services.ServiceError as exc:
            messages.error(request, str(exc))
        return redirect("student_revaluation")
    options = services.reval_options(request.user)
    closed = sorted({o["semester"] for o in options if not o["can_apply"] and not o["request"]})
    return render(request, "portal/student/revaluation.html", {
        "options": [o for o in options if o["can_apply"]], "closed_semesters": closed, "has_results": bool(options), "requests": Revaluation.objects.filter(student=request.user).select_related("course"),
        "days": services.reval_window_days()})


# ======================================================================= faculty (3.0)
@role_required("faculty")
def faculty_dashboard(request):
    courses = []
    for c in Course.objects.filter(faculty=request.user):
        enrolled = services.eligible_students(c).count()
        courses.append({"course": c, "enrolled": enrolled, "entered": Marks.objects.filter(course=c).count()})
    return render(request, "portal/faculty/dashboard.html", {"courses": courses})


@role_required("faculty")
def faculty_marks(request):
    courses = list(Course.objects.filter(faculty=request.user))
    course = next((c for c in courses if c.pk == _int(request.GET.get("course") or request.POST.get("course"), 0, 1, 10 ** 9)), None)
    rows = []
    if course:
        existing = {m.student_id: m for m in Marks.objects.filter(course=course)}
        statuses = {r.student_id: r for r in Result.objects.filter(semester=course.semester)}
        errors = {}
        if request.method == "POST":
            posted = {}
            for s in services.eligible_students(course):
                posted[s.pk] = (request.POST.get(f"cw_{s.pk}", ""), request.POST.get(f"exam_{s.pk}", ""))
            try:
                saved = services.save_marks(request.user, course, posted, request.POST.get("reason", ""))
                messages.success(request, f"Marks saved for {saved} student(s)." if saved else "No changes to save.")
                return redirect(f"{request.path}?course={course.pk}")
            except services.MarksError as exc:
                errors = exc.errors
                messages.error(request, "Nothing was saved. Fix the highlighted rows and submit again.")
            except services.ServiceError as exc:
                messages.error(request, "Nothing was saved. " + str(exc))
        for s in services.eligible_students(course):
            m, rec = existing.get(s.pk), statuses.get(s.pk)
            if request.method == "POST":
                cw, exam = request.POST.get(f"cw_{s.pk}", ""), request.POST.get(f"exam_{s.pk}", "")
            else:
                cw, exam = (m.cw, m.exam) if m else ("", "")
            rows.append({"student": s, "cw": cw, "exam": exam, "error": errors.get(s.pk),
                         "locked": bool(rec and rec.status == Result.PUBLISHED),
                         "status": services.STATUS_LABELS[rec.status] if rec else services.STATUS_LABELS[services.INCOMPLETE]})
    return render(request, "portal/faculty/marks.html", {
        "courses": courses, "course": course, "rows": rows, "reason": request.POST.get("reason", ""),
        "max_cw": settings.MAX_INTERNAL, "max_exam": settings.MAX_EXTERNAL})


@role_required("faculty", "controller")
def analysis(request):
    courses = Course.objects.filter(faculty=request.user) if request.user.is_faculty else Course.objects.all()
    courses = list(courses)
    course = next((c for c in courses if c.pk == _int(request.GET.get("course"), 0, 1, 10 ** 9)), None)
    return render(request, "portal/faculty/analysis.html", {
        "courses": courses, "course": course, "data": services.subject_analysis(course) if course else None})


# ======================================================================= controller
@role_required("controller")
def controller_dashboard(request):
    ctx = {
        "pending": Result.objects.filter(status=Result.PENDING).count(),
        "approved": Result.objects.filter(status=Result.APPROVED).count(),
        "reval_open": Revaluation.objects.filter(status=Revaluation.REQUESTED).count(),
        "students": User.objects.filter(role=User.STUDENT, is_active=True).count(),
        "faculty": User.objects.filter(role=User.FACULTY, is_active=True).count(),
        "courses": Course.objects.count(),
        "activity": AuditLog.objects.select_related("user")[:8],
    }
    return render(request, "portal/controller/dashboard.html", ctx)


@role_required("controller")
def controller_approvals(request):
    status = request.GET.get("status", Result.PENDING)
    qs = Result.objects.select_related("student").order_by("student__username", "semester")
    if status in dict(Result.STATUSES):
        qs = qs.filter(status=status)
    else:
        status = "ALL"
    sem = _int(request.GET.get("semester"))
    if sem:
        qs = qs.filter(semester=sem)
    items = []
    for rec in qs[:200]:
        data = services.compute(rec.student, rec.semester)
        items.append({"rec": rec, "sgpa": data["sgpa"] if data else None, "result": data["result"] if data else "-"})
    return render(request, "portal/controller/approvals.html", {
        "items": items, "status": status, "sem": sem, "statuses": Result.STATUSES, "semesters": SEMESTERS})


@role_required("controller")
def controller_review(request, student_pk, sem):
    student = get_object_or_404(User, pk=student_pk, role=User.STUDENT)
    if request.method == "POST":
        try:
            services.decide_result(request.user, student, sem, request.POST.get("action"), request.POST.get("note"))
            messages.success(request, "Done.")
            return redirect("controller_approvals")
        except services.ServiceError as exc:
            messages.error(request, str(exc))
            return redirect("controller_review", student_pk=student.pk, sem=sem)
    status, note, rec = services.result_state(student, sem)
    if rec is None:
        raise Http404("No result to review yet.")
    return render(request, "portal/controller/review.html", {
        "student": student, "sem": sem, "rec": rec, "data": services.compute(student, sem),
        "changes": MarkChange.objects.filter(student=student, course__semester=sem).select_related("course", "changed_by")})


@role_required("controller")
def controller_missing(request):
    from django.db.models import Max
    top = User.objects.filter(role=User.STUDENT, is_active=True).aggregate(m=Max("semester"))["m"] or 1
    sem = _int(request.GET.get("semester"), top)
    report = services.missing_report(sem)
    return render(request, "portal/controller/missing.html", {"sem": sem, "semesters": SEMESTERS, **report})


@role_required("controller")
def controller_settings(request):
    obj = ExamSettings.get()
    form = SettingsForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        services.audit(request.user, "settings_changed", f"revaluation window {obj.reval_window_days} days")
        messages.success(request, "Settings saved.")
        return redirect("controller_settings")
    return render(request, "portal/controller/settings.html", {"form": form})


@role_required("controller")
def controller_revaluation(request):
    status = request.GET.get("status", Revaluation.REQUESTED)
    qs = Revaluation.objects.select_related("student", "course")
    if status in dict(Revaluation.STATUSES):
        qs = qs.filter(status=status)
    else:
        status = "ALL"
    return render(request, "portal/controller/revaluation.html", {
        "items": qs, "status": status, "statuses": Revaluation.STATUSES, "max_exam": settings.MAX_EXTERNAL})


@role_required("controller")
@require_POST
def controller_reval_decide(request, pk):
    req = get_object_or_404(Revaluation, pk=pk)
    try:
        services.decide_revaluation(request.user, req, request.POST.get("action"),
                                    request.POST.get("new_exam"), request.POST.get("note"))
        messages.success(request, "Decision saved and the student has been notified.")
    except (services.ServiceError, Marks.DoesNotExist) as exc:
        messages.error(request, str(exc) if isinstance(exc, services.ServiceError) else "The marks record is missing.")
    return redirect("controller_revaluation")


# ---- people (student, faculty, controller accounts) ----
@role_required("controller")
def controller_people(request):
    q, role = request.GET.get("q", "").strip(), request.GET.get("role", "")
    qs = User.objects.all().order_by("role", "username")
    if role in dict(User.ROLES):
        qs = qs.filter(role=role)
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(email__icontains=q)
                       | Q(department__icontains=q))
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "portal/controller/people.html", {"page": page, "q": q, "role": role, "roles": User.ROLES})


@role_required("controller")
def controller_person(request, pk=None):
    person = get_object_or_404(User, pk=pk) if pk else None
    form = PersonForm(request.POST or None, instance=person)
    if request.method == "POST" and form.is_valid():
        if person and person.pk == request.user.pk and (not form.cleaned_data["is_active"] or form.cleaned_data["role"] != User.CONTROLLER):
            form.add_error(None, "You cannot deactivate your own account or remove your own Controller role.")
        else:
            saved = form.save()
            services.audit(request.user, "user_saved" if person else "user_created", saved.username)
            messages.success(request, f"Saved {saved.username}.")
            return redirect("controller_people")
    return render(request, "portal/controller/person_form.html", {"form": form, "person": person})


@role_required("controller")
@require_POST
def controller_person_delete(request, pk):
    person = get_object_or_404(User, pk=pk)
    if person.pk == request.user.pk:
        messages.error(request, "You cannot delete your own account.")
    else:
        services.audit(request.user, "user_deleted", person.username)
        person.delete()
        messages.success(request, f"Deleted {person.username}.")
    return redirect("controller_people")


@role_required("controller")
def controller_import(request):
    report = None
    if request.method == "POST":
        upload = request.FILES.get("file")
        if not upload or upload.size > 1_000_000:
            messages.error(request, "Choose a CSV file smaller than 1 MB.")
        else:
            try:
                text = io.TextIOWrapper(upload.file, encoding="utf-8-sig").read()
            except UnicodeDecodeError:
                text = ""
            report = _import_students(request.user, text)
    return render(request, "portal/controller/import.html", {"report": report})


def _import_students(actor, text):
    reader = csv.DictReader(io.StringIO(text))
    needed = {"student_id", "name", "email", "semester"}
    if not reader.fieldnames or not needed.issubset({(f or "").strip().lower() for f in reader.fieldnames}):
        return {"created": 0, "errors": ["The first row must contain at least: student_id, name, email, semester."]}
    created, errors = 0, []
    for line, raw in enumerate(reader, start=2):
        if line > 501:
            errors.append("Stopped after 500 rows.")
            break
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        sid, sem = row.get("student_id", ""), _int(row.get("semester"))
        if not sid or not row.get("name") or not row.get("email") or not sem:
            errors.append(f"Line {line}: student_id, name, email and a semester from 1 to 8 are required.")
            continue
        if User.objects.filter(Q(username__iexact=sid) | Q(email__iexact=row["email"])).exists():
            errors.append(f"Line {line}: {sid} or its email already exists.")
            continue
        try:
            with transaction.atomic():
                user = User(username=sid, first_name=row["name"][:80], email=row["email"].lower(), role=User.STUDENT,
                            department=row.get("department", "")[:100], programme=row.get("programme", "")[:100], semester=sem)
                user.full_clean(exclude=["password"])
                user.set_password(row.get("password") or settings.DEFAULT_IMPORT_PASSWORD)
                user.save()
            created += 1
        except Exception:
            errors.append(f"Line {line}: {sid} could not be created. Check the values.")
    if created:
        services.audit(actor, "students_imported", f"{created} created")
    return {"created": created, "errors": errors[:50]}


# ---- courses ----
@role_required("controller")
def controller_courses(request):
    sem = _int(request.GET.get("semester"))
    qs = Course.objects.select_related("faculty").annotate(entries=Count("marks"))
    if sem:
        qs = qs.filter(semester=sem)
    return render(request, "portal/controller/courses.html", {"courses": qs, "sem": sem, "semesters": SEMESTERS})


@role_required("controller")
def controller_course(request, pk=None):
    course = get_object_or_404(Course, pk=pk) if pk else None
    form = CourseForm(request.POST or None, instance=course)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        services.audit(request.user, "course_saved", saved.code)
        messages.success(request, f"Saved {saved.code}.")
        return redirect("controller_courses")
    return render(request, "portal/controller/course_form.html", {"form": form, "course": course})


@role_required("controller")
@require_POST
def controller_course_delete(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if Marks.objects.filter(course=course).exists() or Result.objects.filter(semester=course.semester, status=Result.PUBLISHED).exists():
        messages.error(request, "This course has marks or belongs to a published semester, so it cannot be deleted.")
    else:
        services.audit(request.user, "course_deleted", course.code)
        course.delete()
        messages.success(request, f"Deleted {course.code}.")
    return redirect("controller_courses")


# ---- reports (6.0) ----
def _report_params(request):
    sem = _int(request.GET.get("semester"), 1)
    dept = request.GET.get("department", "").strip()
    return sem, dept


@role_required("controller")
def controller_reports(request):
    sem, dept = _report_params(request)
    sheet, stats = services.result_sheet(sem, dept)
    departments = User.objects.filter(role=User.STUDENT).exclude(department="").values_list("department", flat=True).distinct()
    return render(request, "portal/controller/reports.html", {
        "sem": sem, "dept": dept, "sheet": sheet, "stats": stats, "semesters": SEMESTERS,
        "departments": sorted(set(departments)), "courses": services.semester_courses(sem)})


@role_required("controller")
def controller_reports_csv(request):
    sem, dept = _report_params(request)
    sheet, _ = services.result_sheet(sem, dept)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="result-sheet-semester-{sem}.csv"'
    services.write_result_csv(response, sem, sheet)
    return response
