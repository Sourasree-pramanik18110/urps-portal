from .models import Notification

# (label, url name, extra url names that also highlight the item)
NAV = {
    "student": [("Dashboard", "student_dashboard", ()), ("My results", "student_results", ()),
                ("Revaluation", "student_revaluation", ()), ("Grade planner", "student_planner", ()),
                ("Notifications", "notifications", ()), ("Profile", "profile", ("password_change",))],
    "faculty": [("Dashboard", "faculty_dashboard", ()), ("Marks entry", "faculty_marks", ()),
                ("Subject analysis", "analysis", ()), ("Notifications", "notifications", ()),
                ("Profile", "profile", ("password_change",))],
    "controller": [("Dashboard", "controller_dashboard", ()), ("Missing marks", "controller_missing", ()), ("Approvals", "controller_approvals", ("controller_review",)),
                   ("Revaluation", "controller_revaluation", ()), ("People", "controller_people", ("controller_person", "controller_import")),
                   ("Courses", "controller_courses", ("controller_course",)), ("Reports", "controller_reports", ()),
                   ("Subject analysis", "analysis", ()), ("Settings", "controller_settings", ()),
                   ("Notifications", "notifications", ()), ("Profile", "profile", ("password_change",))],
}


def shell(request):
    """Adds the sidebar items and unread count to every template."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    match = getattr(request, "resolver_match", None)
    current = match.url_name if match else ""
    items = [{"label": label, "url": name, "active": current == name or current in extra}
             for label, name, extra in NAV.get(user.role, [])]
    return {"nav_items": items, "unread_count": Notification.objects.filter(user=user, read=False).count()}
