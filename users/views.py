from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, JsonResponse
from django.shortcuts import redirect, render, get_object_or_404
from django.views.decorators.http import require_POST

from .forms import LoginForm, SignupForm, ParentLinkRequestForm


def login_view(request: HttpRequest):
    if request.user.is_authenticated:
        # Redirect based on user role
        if request.user.role == "instructor":
            return redirect("instructor-courses")
        elif request.user.role == "parent":
            return redirect("parent-dashboard")
        return redirect("courses")

    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data["username"]
            password = form.cleaned_data["password"]
            user = authenticate(request, username=username, password=password)
            if user:
                # Check if user is an unapproved instructor
                if user.role == "instructor" and not user.can_create_courses:
                    from .models import InstructorSignInNotification
                    # Create notification if instructor doesn't have permission and no unreviewed notification exists
                    unreviewed_exists = InstructorSignInNotification.objects.filter(
                        instructor=user,
                        is_reviewed=False
                    ).exists()
                    if not unreviewed_exists:
                        InstructorSignInNotification.objects.create(instructor=user)
                    # Don't log them in, redirect to waiting page with username
                    from django.urls import reverse
                    waiting_url = reverse("instructor-waiting") + f"?username={username}"
                    return redirect(waiting_url)
                
                # Only log in if approved instructor or non-instructor
                login(request, user)
                if user.role == "instructor":
                    return redirect("instructor-courses")
                elif user.role == "parent":
                    return redirect("parent-dashboard")
                return redirect("courses")
    else:
        form = LoginForm()

    return render(request, "users/login.html", {"form": form})


def signup_view(request: HttpRequest):
    if request.user.is_authenticated:
        # Redirect based on user role
        if request.user.role == "instructor":
            return redirect("instructor-courses")
        elif request.user.role == "parent":
            return redirect("parent-dashboard")
        return redirect("courses")

    if request.method == "POST":
        form = SignupForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data["password"])
            
            # Save CV file if provided
            if 'cv_file' in request.FILES:
                user.cv_file = request.FILES['cv_file']
            
            # Save phone number if provided
            if form.cleaned_data.get('phone_number'):
                user.phone_number = form.cleaned_data['phone_number']
            
            user.save()
            
            # Create notification if instructor signs up
            if user.role == "instructor":
                from .models import InstructorSignInNotification
                # Always create notification for new instructor signup
                InstructorSignInNotification.objects.create(instructor=user)
                # Don't log in unapproved instructors, redirect to waiting page
                if not user.can_create_courses:
                    from django.urls import reverse
                    waiting_url = reverse("instructor-waiting") + f"?username={user.username}&signedup=1"
                    return redirect(waiting_url)
            
            # Only log in if approved instructor or non-instructor
            login(request, user)
            if user.role == "instructor":
                return redirect("instructor-courses")
            elif user.role == "parent":
                return redirect("parent-dashboard")
            return redirect("courses")
    else:
        form = SignupForm()

    return render(request, "users/signup.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("login")


def instructor_waiting_view(request: HttpRequest):
    """Show waiting page for instructors without permission"""
    from .models import CustomUser
    username = request.GET.get("username")
    is_after_signup = request.GET.get("signedup", False)  # Check if coming from signup
    
    # Try to get user from session first, then from username parameter
    if request.user.is_authenticated:
        if request.user.role != "instructor":
            return redirect("courses")
        user = request.user
    elif username:
        try:
            user = CustomUser.objects.get(username=username, role=CustomUser.Role.INSTRUCTOR)
            is_after_signup = True  # If accessed via username parameter, likely after signup
        except CustomUser.DoesNotExist:
            return redirect("login")
    else:
        return redirect("login")
    
    # Refresh user from database to get latest permission status
    user = CustomUser.objects.get(pk=user.pk)
    
    # Check if they now have permission (in case admin approved while they were on this page)
    if user.can_create_courses:
        # If they're not logged in, redirect to login so they can log in with approval
        if not request.user.is_authenticated:
            return redirect("login")
        return redirect("instructor-courses")
    
    context = {
        "instructor": user,
        "is_after_signup": is_after_signup or not request.user.is_authenticated,
    }
    return render(request, "users/instructor_waiting.html", context)


@require_POST
def request_student_link(request: HttpRequest):
    """
    Parent requests to link with student account.
    Student must accept the request for the link to be created.
    """
    from .models import CustomUser, ParentLinkRequest, StudentParentLink
    from django.db import transaction
    from django.core.exceptions import ValidationError
    import logging
    
    logger = logging.getLogger(__name__)
    
    if not request.user.is_authenticated:
        messages.error(request, "You must be logged in to send link requests.")
        return redirect("login")
    
    if request.user.role != CustomUser.Role.PARENT:
        messages.error(request, "Only parents can send link requests to students.")
        return redirect("parent-link-child")
    
    form = ParentLinkRequestForm(request.POST)
    
    if not form.is_valid():
        errors = form.errors.get('student_username', [])
        if errors:
            messages.error(request, f"✗ {errors[0]}")
        else:
            for field, field_errors in form.errors.items():
                for error in field_errors:
                    messages.error(request, f"✗ {field}: {error}")
        return redirect("parent-link-child")
    
    student_username = form.cleaned_data['student_username']
    message = form.cleaned_data.get('message', '').strip()
    
    try:
        student = CustomUser.objects.get(username=student_username, role=CustomUser.Role.STUDENT)
        
        # Check if already linked
        if StudentParentLink.objects.filter(parent=request.user, student=student).exists():
            messages.warning(request, f"You are already linked with {student_username}.")
            return redirect("parent-link-child")
        
        # Create or update request
        with transaction.atomic():
            # Check if request already exists
            existing_request = ParentLinkRequest.objects.filter(
                parent=request.user,
                student=student
            ).first()
            
            if existing_request:
                # Only update if it was rejected - allow resending
                if existing_request.status == ParentLinkRequest.Status.REJECTED:
                    existing_request.status = ParentLinkRequest.Status.PENDING
                    existing_request.message = message
                    existing_request.responded_at = None
                    existing_request.reviewed_by = None
                    existing_request.save()
                    messages.success(request, f"✓ Link request sent to {student_username}. Waiting for admin approval.")
                elif existing_request.status == ParentLinkRequest.Status.PENDING:
                    messages.info(request, f"You already have a pending request with {student_username}. Waiting for admin approval.")
                elif existing_request.status == ParentLinkRequest.Status.ACCEPTED:
                    messages.warning(request, f"Your request with {student_username} has already been approved. You are now linked.")
                else:
                    messages.warning(request, f"Request with {student_username} is already {existing_request.get_status_display().lower()}.")
            else:
                # Create new request
                link_request = ParentLinkRequest(
                    parent=request.user,
                    student=student,
                    message=message,
                    status=ParentLinkRequest.Status.PENDING
                )
                link_request.full_clean()  # Validate before saving
                link_request.save()
                messages.success(request, f"✓ Link request sent to {student_username}. Waiting for admin approval.")
        
        return redirect("parent-link-child")
    
    except CustomUser.DoesNotExist:
        messages.error(request, f"✗ No student account found with username '{student_username}'. Please check the username and try again.")
    except ValidationError as e:
        error_msg = str(e) if isinstance(e, str) else str(list(e.message_dict.values())[0][0]) if hasattr(e, 'message_dict') else "Validation error occurred."
        messages.error(request, f"✗ {error_msg}")
    except Exception as e:
        logger.error(f"Error creating link request: {str(e)}", exc_info=True)
        messages.error(request, f"✗ An error occurred while sending the request. Please try again later.")
    
    return redirect("parent-link-child")


# Student accept/reject views removed - admin approval only
