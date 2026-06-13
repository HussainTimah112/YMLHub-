from django.shortcuts import redirect
from django.urls import reverse, NoReverseMatch
import logging

logger = logging.getLogger(__name__)


class RedirectParentToDashboardMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        # Use lazy reverse to avoid issues during initialization
        self.allowed_paths = []
        try:
            self.allowed_paths = [
                reverse('profile'),
                reverse('login'),
                reverse('logout'),
                reverse('parent-dashboard'),
                reverse('parent-link-child'),
                reverse('request-student-link'),
                reverse('courses'),
                reverse('support_ticket_list'),
                reverse('support_ticket_create'),
                reverse('set_language'),
                '/profile/',
                '/login/',
                '/logout/',
                '/dashboard/parent/',
                '/dashboard/parent/link-child/',
                '/accounts/parent/request-link/',
                '/courses/',
                '/support/',
                '/admin/',
                '/static/',
                '/media/',
                '/set-language/',
            ]
        except NoReverseMatch as e:
            logger.warning(f"Could not reverse URLs in middleware init: {e}")
            # Fallback to hardcoded paths if reverse fails
            self.allowed_paths = [
                '/profile/',
                '/login/',
                '/logout/',
                '/dashboard/parent/',
                '/dashboard/parent/link-child/',
                '/accounts/parent/request-link/',
                '/courses/',
                '/support/',
                '/admin/',
                '/static/',
                '/media/',
                '/set-language/',
            ]

    def __call__(self, request):
        user = request.user
        path = request.path

        # Only process if user is authenticated and is a parent
        if user.is_authenticated and getattr(user, 'role', None) == 'parent':
            # Normalize path (remove trailing slash for comparison)
            normalized_path = path.rstrip('/') or '/'
            
            # Check if path is allowed - more robust checking
            is_allowed = False
            
            # Check against allowed paths
            for allowed_path in self.allowed_paths:
                normalized_allowed = allowed_path.rstrip('/') or '/'
                if normalized_path == normalized_allowed or normalized_path.startswith(normalized_allowed + '/'):
                    is_allowed = True
                    break
            
            # Also allow static/media files and any API endpoints (e.g., /api/, /accounts/api/, etc.)
            if (
                path.startswith('/static/')
                or path.startswith('/media/')
                or '/api/' in path
                or path.startswith('/accounts/parent/')
                or path.startswith('/accounts/api/')
                or path.startswith('/set-language/')
            ):
                is_allowed = True
            
            # If not allowed, redirect to parent dashboard
            if not is_allowed and not path.startswith('/admin/'):
                try:
                    return redirect('parent-dashboard')
                except NoReverseMatch:
                    # Fallback to hardcoded URL if reverse fails
                    return redirect('/dashboard/parent/')

        return self.get_response(request)
