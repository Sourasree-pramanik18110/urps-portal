from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from .models import User


class IdentityBackend(ModelBackend):
    """Sign in with either the ID (username) or the email address, case-insensitive."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        identity = (username or kwargs.get("identity") or "").strip()
        if not identity or password is None:
            return None
        user = User.objects.filter(Q(username__iexact=identity) | Q(email__iexact=identity)).first() \
            if identity else None
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
