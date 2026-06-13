from django.shortcuts import redirect
from django.urls import reverse


class InstructorApprovalMiddleware:
    """
    Middleware to ensure unapproved instructors are redirected to waiting page.
    Prevents unapproved instructors from accessing any authenticated routes.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        # URLs that unapproved instructors can access (using URL names)
        try:
            self.allowed_urls = [
                reverse('logout'),
                reverse('instructor-waiting'),
                reverse('login'),
                reverse('signup'),
            ]
        except:
            # Fallback to path patterns if reverse fails during initialization
            self.allowed_urls = [
                '/accounts/logout/',
                '/accounts/instructor/waiting/',
                '/accounts/login/',
                '/accounts/signup/',
            ]

    def __call__(self, request):
        # Check if user is authenticated and is an unapproved instructor
        if (request.user.is_authenticated and 
            request.user.role == "instructor" and 
            not request.user.can_create_courses):
            
            # Allow access to specific URLs
            path = request.path
            if any(path.startswith(allowed) for allowed in self.allowed_urls):
                return self.get_response(request)
            
            # Also allow static and media files
            if path.startswith('/static/') or path.startswith('/media/'):
                return self.get_response(request)
            
            # Redirect to waiting page for all other URLs
            return redirect(reverse("instructor-waiting"))
        
        return self.get_response(request)
