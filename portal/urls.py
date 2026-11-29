from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.home, name="home"),
    path("login/", v.login_view, name="login"),
    path("logout/", v.logout_view, name="logout"),
    path("signup/", v.signup_view, name="signup"),
    path("profile/", v.profile, name="profile"),
    path("profile/password/", v.PortalPasswordChange.as_view(), name="password_change"),
    path("notifications/", v.notifications, name="notifications"),
    path("analysis/", v.analysis, name="analysis"),

    path("student/", v.student_dashboard, name="student_dashboard"),
    path("student/results/", v.student_results, name="student_results"),
    path("student/planner/", v.student_planner, name="student_planner"),
    path("student/revaluation/", v.student_revaluation, name="student_revaluation"),

    path("faculty/", v.faculty_dashboard, name="faculty_dashboard"),
    path("faculty/marks/", v.faculty_marks, name="faculty_marks"),

    path("controller/", v.controller_dashboard, name="controller_dashboard"),
    path("controller/approvals/", v.controller_approvals, name="controller_approvals"),
    path("controller/approvals/<int:student_pk>/<int:sem>/", v.controller_review, name="controller_review"),
    path("controller/missing/", v.controller_missing, name="controller_missing"),
    path("controller/settings/", v.controller_settings, name="controller_settings"),
    path("controller/revaluation/", v.controller_revaluation, name="controller_revaluation"),
    path("controller/revaluation/<int:pk>/", v.controller_reval_decide, name="controller_reval_decide"),
    path("controller/people/", v.controller_people, name="controller_people"),
    path("controller/people/new/", v.controller_person, name="controller_person"),
    path("controller/people/import/", v.controller_import, name="controller_import"),
    path("controller/people/<int:pk>/", v.controller_person, name="controller_person"),
    path("controller/people/<int:pk>/delete/", v.controller_person_delete, name="controller_person_delete"),
    path("controller/courses/", v.controller_courses, name="controller_courses"),
    path("controller/courses/new/", v.controller_course, name="controller_course"),
    path("controller/courses/<int:pk>/", v.controller_course, name="controller_course"),
    path("controller/courses/<int:pk>/delete/", v.controller_course_delete, name="controller_course_delete"),
    path("controller/reports/", v.controller_reports, name="controller_reports"),
    path("controller/reports/csv/", v.controller_reports_csv, name="controller_reports_csv"),
]
