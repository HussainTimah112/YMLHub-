from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

def instructor_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        u = request.user
        if hasattr(u, "role") and u.role in ("instructor", "admin"):
            # Check if instructor is approved (admins are always approved)
            if u.role == "instructor" and not u.can_create_courses:
                return redirect("instructor-waiting")
            return view_func(request, *args, **kwargs)
        raise PermissionDenied("Instructor access only")
    return _wrapped
