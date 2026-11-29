from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q

from .models import Course, ExamSettings, Result, User


def _email_taken(email, exclude_pk=None):
    qs = User.objects.filter(email__iexact=email)
    return qs.exclude(pk=exclude_pk).exists() if email else False


class SignupForm(UserCreationForm):
    full_name = forms.CharField(max_length=80)
    email = forms.EmailField()

    class Meta:
        model = User
        fields = ("username", "full_name", "email", "programme", "department", "semester")
        labels = {"username": "Student ID"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["semester"].required = True
        self.fields["semester"].widget = forms.Select(choices=[("", "Select")] + [(i, f"Semester {i}") for i in range(1, 9)])
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "field")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if _email_taken(email):
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role, user.first_name = User.STUDENT, self.cleaned_data["full_name"].strip()
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm):
    full_name = forms.CharField(max_length=80)

    class Meta:
        model = User
        fields = ("full_name", "email", "phone")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].initial = self.instance.first_name
        self.fields["email"].required = True
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "field")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if _email_taken(email, self.instance.pk):
            raise forms.ValidationError("Another account already uses this email.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["full_name"].strip()
        if commit:
            user.save()
        return user


class PersonForm(forms.ModelForm):
    """Exam Controller adds or edits a student, faculty member or another controller (FR-1.5, FR-2.1, FR-2.2)."""
    full_name = forms.CharField(max_length=80)
    password = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False),
                               help_text="Required for a new account. Leave blank to keep the current password.")

    class Meta:
        model = User
        fields = ("username", "full_name", "email", "role", "department", "programme", "semester", "phone", "is_active")
        labels = {"username": "ID (roll number or staff ID)", "is_active": "Account active"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].initial = self.instance.first_name
        self.fields["email"].required = True
        self.fields["semester"].widget = forms.Select(choices=[("", "-")] + [(i, f"Semester {i}") for i in range(1, 9)])
        for name, f in self.fields.items():
            if name != "is_active":
                f.widget.attrs.setdefault("class", "field")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This ID already exists.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if _email_taken(email, self.instance.pk):
            raise forms.ValidationError("Another account already uses this email.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("role") == User.STUDENT and not data.get("semester"):
            self.add_error("semester", "Choose the student's current semester.")
        if not self.instance.pk and not data.get("password"):
            self.add_error("password", "Set a password for the new account.")
        if data.get("password"):
            try:
                password_validation.validate_password(data["password"], self.instance)
            except forms.ValidationError as exc:
                self.add_error("password", exc)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["full_name"].strip()
        if user.role != User.STUDENT:
            user.semester = None
        if self.cleaned_data.get("password"):
            user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ("code", "title", "credits", "semester", "department", "faculty")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["faculty"].queryset = User.objects.filter(role=User.FACULTY, is_active=True).order_by("username")
        self.fields["faculty"].label_from_instance = lambda u: f"{u.display_name} ({u.username})"
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "field")

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()

    def clean(self):
        """Published results depend on a semester's courses and credits, so those are locked once published."""
        data = super().clean()
        sem, credits = data.get("semester"), data.get("credits")
        if not sem:
            return data
        locked = Result.objects.filter(semester=sem, status=Result.PUBLISHED).exists()
        if not self.instance.pk and locked:
            self.add_error("semester", f"Results for semester {sem} are already published, so its course list is locked.")
        if self.instance.pk:
            old = Course.objects.get(pk=self.instance.pk)
            old_locked = Result.objects.filter(semester=old.semester, status=Result.PUBLISHED).exists()
            if old_locked and (sem != old.semester or credits != old.credits):
                self.add_error(None, "Semester and credits cannot change once results for that semester are published.")
            if sem != old.semester and locked:
                self.add_error("semester", f"Results for semester {sem} are already published.")
        return data


class SettingsForm(forms.ModelForm):
    class Meta:
        model = ExamSettings
        fields = ("reval_window_days",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reval_window_days"].widget.attrs.update({"class": "field", "min": 1, "max": 60})
