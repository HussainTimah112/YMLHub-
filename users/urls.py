from django.urls import path

from . import api
from .views import (
    login_view, logout_view, signup_view, instructor_waiting_view,
    request_student_link
)

urlpatterns = [
    path("signup/", signup_view, name="signup"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("instructor/waiting/", instructor_waiting_view, name="instructor-waiting"),
    path("parent/request-link/", request_student_link, name="request-student-link"),
    # API
    path(
        "api/update-profile/",
        api.UpdateUserProfileView.as_view(),
        name="update-profile",
    ),
    path(
        "api/update-profile-picture/",
        api.update_profile_picture,
        name="update_profile_picture",
    ),
    # Parent-Student Linking API
    path("api/parent-link/validate/", api.validate_student_username, name="api-validate-student-username"),
    path("api/parent-link/request/", api.request_student_link_api, name="api-request-student-link"),
    path("api/parent-link/requests/", api.get_parent_link_requests, name="api-get-link-requests"),
    path("api/parent-link/status/<int:request_id>/", api.check_link_status, name="api-check-link-status"),
]
