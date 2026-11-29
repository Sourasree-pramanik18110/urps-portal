from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class User(AbstractUser):
    """Student, Faculty or Exam Controller. `username` holds the ID (e.g. TMSL-2023-001)."""
    STUDENT, FACULTY, CONTROLLER = "student", "faculty", "controller"
    ROLES = [(STUDENT, "Student"), (FACULTY, "Faculty"), (CONTROLLER, "Exam Controller")]

    role = models.CharField(max_length=12, choices=ROLES, default=STUDENT)
    department = models.CharField(max_length=100, blank=True)
    programme = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    semester = models.PositiveSmallIntegerField(null=True, blank=True,
                                                validators=[MinValueValidator(1), MaxValueValidator(8)])
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    @property
    def display_name(self):
        return self.first_name or self.username

    @property
    def is_student(self):
        return self.role == self.STUDENT

    @property
    def is_faculty(self):
        return self.role == self.FACULTY

    @property
    def is_controller(self):
        return self.role == self.CONTROLLER

    def __str__(self):
        return f"{self.username} ({self.display_name})"


class Course(models.Model):
    code = models.CharField(max_length=12, unique=True)
    title = models.CharField(max_length=120)
    credits = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    semester = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    department = models.CharField(max_length=100, blank=True)
    faculty = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                limit_choices_to={"role": "faculty"}, related_name="courses_taught")

    class Meta:
        ordering = ["semester", "code"]

    def __str__(self):
        return f"{self.code} {self.title}"


class Marks(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="marks")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="marks")
    cw = models.PositiveSmallIntegerField("internal marks")
    exam = models.PositiveSmallIntegerField("external marks")
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("student", "course")

    @property
    def total(self):
        return self.cw + self.exam


class Result(models.Model):
    """Approval state of one student's result for one semester. No row = marks still incomplete."""
    PENDING, APPROVED, REJECTED, MODIFICATION, PUBLISHED = "PENDING", "APPROVED", "REJECTED", "MODIFICATION", "PUBLISHED"
    STATUSES = [(PENDING, "Awaiting approval"), (APPROVED, "Approved"), (REJECTED, "Rejected"),
                (MODIFICATION, "Sent back for changes"), (PUBLISHED, "Published")]

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="results")
    semester = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=12, choices=STATUSES, default=PENDING)
    note = models.CharField(max_length=300, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("student", "semester")

    def __str__(self):
        return f"{self.student.username} sem {self.semester}: {self.status}"


class Revaluation(models.Model):
    REQUESTED, ACCEPTED, REJECTED = "REQUESTED", "ACCEPTED", "REJECTED"
    STATUSES = [(REQUESTED, "Under review"), (ACCEPTED, "Accepted"), (REJECTED, "Rejected")]

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="revaluations")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="revaluations")
    reason = models.CharField(max_length=300)
    status = models.CharField(max_length=10, choices=STATUSES, default=REQUESTED)
    old_exam = models.PositiveSmallIntegerField()
    new_exam = models.PositiveSmallIntegerField(null=True, blank=True)
    decision_note = models.CharField(max_length=300, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("student", "course")   # one request per course
        ordering = ["-created_at"]


class MarkChange(models.Model):
    """FR-3.5: every correction of marks that were already saved, with the reason."""
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="changes")
    old_cw = models.PositiveSmallIntegerField()
    old_exam = models.PositiveSmallIntegerField()
    new_cw = models.PositiveSmallIntegerField()
    new_exam = models.PositiveSmallIntegerField()
    reason = models.CharField(max_length=300)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at", "-id"]


class ExamSettings(models.Model):
    """One row of settings the Exam Controller controls (FR-5.6)."""
    reval_window_days = models.PositiveSmallIntegerField(
        "Revaluation window (days)", default=7, validators=[MinValueValidator(1), MaxValueValidator(60)],
        help_text="How many days after publication a student can request revaluation.")
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={"reval_window_days": settings.REVAL_WINDOW_DAYS})
        return obj


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    text = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at", "-id"]


class AuditLog(models.Model):
    """NFR-10: who did what and when for marks, approvals, revaluation and account changes."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=40)
    detail = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
