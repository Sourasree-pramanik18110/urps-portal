from django import template

from ..models import Result, Revaluation

register = template.Library()
LABELS = {**dict(Result.STATUSES), **dict(Revaluation.STATUSES), "INCOMPLETE": "Marks pending"}
CLASSES = {"PUBLISHED": "", "APPROVED": "", "ACCEPTED": "", "PENDING": "warn", "MODIFICATION": "warn",
           "REQUESTED": "warn", "REJECTED": "bad", "INCOMPLETE": "mute"}


@register.filter
def pill(status):
    return CLASSES.get(status, "mute")


@register.filter
def label(status):
    return LABELS.get(status, status)


@register.filter
def initials(user):
    parts = (user.display_name or "?").split()
    return "".join(p[0] for p in parts[:2]).upper()
