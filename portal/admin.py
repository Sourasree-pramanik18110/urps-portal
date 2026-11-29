from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import AuditLog, Course, Marks, Notification, Result, Revaluation, User


@admin.register(User)
class PortalUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("URPS", {"fields": ("role", "department", "programme", "phone", "semester")}),)
    list_display = ("username", "first_name", "role", "department", "semester", "is_active")
    list_filter = ("role", "department", "is_active")


admin.site.register([Course, Marks, Result, Revaluation, Notification, AuditLog])
