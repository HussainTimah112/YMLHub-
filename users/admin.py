from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils import timezone
from django.utils.html import format_html
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages as django_messages

from .models import CustomUser, StudentParentLink, InstructorSignInNotification, ParentLinkRequest
from .forms import InstructorSignInNotificationAdminForm


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ("username", "email", "role", "phone_number", "has_cv", "can_create_courses", "is_staff", "is_active")
    list_filter = ("role", "can_create_courses", "is_staff", "is_active")

    fieldsets = UserAdmin.fieldsets + (
        ("Additional Info", {
            "fields": ("role", "phone_number", "cv_file", "can_create_courses")
        }),
    )

    def has_cv(self, obj):
        """Check if instructor has uploaded CV"""
        if obj.role == CustomUser.Role.INSTRUCTOR:
            return "Yes" if obj.cv_file else "No"
        return "N/A"
    has_cv.short_description = "Has CV"

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "email",
                    "role",
                    "password1",
                    "password2",
                    "is_active",
                ),
            },
        ),
    )

    search_fields = ("username", "email")
    ordering = ("username",)
    
    def has_delete_permission(self, request, obj=None):
        # Allow superusers and admin role users to delete users
        if request.user.is_superuser:
            return True
        if request.user.is_staff and hasattr(request.user, 'role'):
            return request.user.role == CustomUser.Role.ADMIN
        return False
    
    def save_model(self, request, obj, form, change):
        # If granting permission to instructor, mark their notifications as reviewed
        if change and obj.role == CustomUser.Role.INSTRUCTOR:
            if obj.can_create_courses:
                # Mark all unreviewed notifications for this instructor as reviewed
                InstructorSignInNotification.objects.filter(
                    instructor=obj,
                    is_reviewed=False
                ).update(
                    is_reviewed=True,
                    reviewed_by=request.user,
                    reviewed_at=timezone.now()
                )
        super().save_model(request, obj, form, change)


@admin.register(StudentParentLink)
class StudentParentLinkAdmin(admin.ModelAdmin):
    list_display = ("parent_username", "student_username", "created_at")
    list_filter = ("created_at",)
    search_fields = ("parent__username", "student__username")
    ordering = ("-created_at",)
    readonly_fields = ("created_at",)

    def parent_username(self, obj):
        return obj.parent.username

    parent_username.short_description = "Parent Username"

    def student_username(self, obj):
        return obj.student.username

    student_username.short_description = "Student Username"

    class Meta:
        verbose_name = "Student-Parent Link"
        verbose_name_plural = "Student-Parent Links"


@admin.register(ParentLinkRequest)
class ParentLinkRequestAdmin(admin.ModelAdmin):
    """
    Admin interface for parent link requests.
    Admin must approve/reject all requests - students do not receive notifications.
    """
    list_display = ("parent_username", "student_username", "status", "requested_at", "reviewed_by", "responded_at", "approve_button", "reject_button")
    list_filter = ("status", "requested_at", "responded_at")
    search_fields = ("parent__username", "student__username", "message")
    ordering = ("-requested_at",)
    readonly_fields = ("requested_at", "responded_at", "reviewed_by")
    actions = ["approve_requests", "reject_requests"]
    
    def get_queryset(self, request):
        """Return all parent link requests"""
        qs = super().get_queryset(request)
        return qs.select_related('parent', 'student', 'reviewed_by')
    
    fieldsets = (
        ("Request Information", {
            "fields": ("parent", "student", "status", "message")
        }),
        ("Review Information", {
            "fields": ("reviewed_by", "requested_at", "responded_at")
        }),
    )

    def parent_username(self, obj):
        return obj.parent.username
    parent_username.short_description = "Parent"

    def student_username(self, obj):
        return obj.student.username
    student_username.short_description = "Student"
    
    def approve_button(self, obj):
        if obj.status == ParentLinkRequest.Status.PENDING:
            return format_html(
                '<a class="button" href="{}" style="background-color: #28a745; color: white; padding: 5px 10px; text-decoration: none; border-radius: 3px;">Approve</a>',
                f"/admin/users/parentlinkrequest/{obj.id}/approve/"
            )
        return format_html('<span style="color: green;">✓ Approved</span>') if obj.status == ParentLinkRequest.Status.ACCEPTED else ''
    approve_button.short_description = "Actions"
    
    def reject_button(self, obj):
        if obj.status == ParentLinkRequest.Status.PENDING:
            return format_html(
                '<a class="button" href="{}" style="background-color: #dc3545; color: white; padding: 5px 10px; text-decoration: none; border-radius: 3px; margin-left: 5px;">Reject</a>',
                f"/admin/users/parentlinkrequest/{obj.id}/reject/"
            )
        return format_html('<span style="color: red;">✗ Rejected</span>') if obj.status == ParentLinkRequest.Status.REJECTED else ''
    reject_button.short_description = ""
    
    def approve_requests(self, request, queryset):
        """Approve selected parent link requests"""
        count = 0
        for link_request in queryset.filter(status=ParentLinkRequest.Status.PENDING):
            try:
                link_request.approve_by_admin(request.user)
                count += 1
            except ValueError as e:
                self.message_user(request, f"Error approving request {link_request.id}: {str(e)}", level='error')
        self.message_user(request, f"Approved {count} parent link request(s).")
    approve_requests.short_description = "Approve selected requests"
    
    def reject_requests(self, request, queryset):
        """Reject selected parent link requests"""
        count = 0
        for link_request in queryset.filter(status=ParentLinkRequest.Status.PENDING):
            try:
                link_request.reject_by_admin(request.user)
                count += 1
            except ValueError as e:
                self.message_user(request, f"Error rejecting request {link_request.id}: {str(e)}", level='error')
        self.message_user(request, f"Rejected {count} parent link request(s).")
    reject_requests.short_description = "Reject selected requests"
    
    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:request_id>/approve/',
                self.admin_site.admin_view(self.approve_request),
                name='parentlinkrequest_approve',
            ),
            path(
                '<int:request_id>/reject/',
                self.admin_site.admin_view(self.reject_request),
                name='parentlinkrequest_reject',
            ),
        ]
        return custom_urls + urls
    
    def approve_request(self, request, request_id):
        """Admin view to approve a parent link request"""
        link_request = get_object_or_404(ParentLinkRequest, id=request_id)
        if link_request.status == ParentLinkRequest.Status.PENDING:
            try:
                link_request.approve_by_admin(request.user)
                django_messages.success(request, f"Parent link request from {link_request.parent.username} to {link_request.student.username} has been approved.")
            except ValueError as e:
                django_messages.error(request, f"Error: {str(e)}")
        else:
            django_messages.warning(request, "This request has already been processed.")
        return redirect('admin:users_parentlinkrequest_changelist')
    
    def reject_request(self, request, request_id):
        """Admin view to reject a parent link request"""
        link_request = get_object_or_404(ParentLinkRequest, id=request_id)
        if link_request.status == ParentLinkRequest.Status.PENDING:
            try:
                link_request.reject_by_admin(request.user)
                django_messages.success(request, f"Parent link request from {link_request.parent.username} to {link_request.student.username} has been rejected.")
            except ValueError as e:
                django_messages.error(request, f"Error: {str(e)}")
        else:
            django_messages.warning(request, "This request has already been processed.")
        return redirect('admin:users_parentlinkrequest_changelist')
    
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        from .models import ParentLinkRequest
        pending_count = ParentLinkRequest.objects.filter(status=ParentLinkRequest.Status.PENDING).count()
        extra_context['pending_count'] = pending_count
        if pending_count > 0:
            self.message_user(
                request,
                f"You have {pending_count} pending parent link request(s) waiting for approval.",
                level='warning'
            )
        return super().changelist_view(request, extra_context=extra_context)


@admin.register(InstructorSignInNotification)
class InstructorSignInNotificationAdmin(admin.ModelAdmin):
    form = InstructorSignInNotificationAdminForm
    list_display = ("instructor", "instructor_email", "instructor_phone", "has_cv", "sign_in_time", "is_reviewed", "reviewed_by", "reviewed_at", "approve_button")
    list_filter = ("is_reviewed", "sign_in_time")
    search_fields = ("instructor__username", "instructor__email", "instructor__phone_number")
    readonly_fields = ("instructor", "sign_in_time", "reviewed_by", "reviewed_at", "instructor_details")
    ordering = ("-sign_in_time",)
    date_hierarchy = "sign_in_time"
    actions = ["approve_instructors", "mark_as_reviewed"]
    
    fieldsets = (
        ("Instructor Information", {
            "fields": ("instructor", "instructor_details", "sign_in_time")
        }),
        ("Review Status", {
            "fields": ("is_reviewed", "can_create_courses", "reviewed_by", "reviewed_at", "notes")
        }),
    )
    
    def instructor_email(self, obj):
        return obj.instructor.email
    instructor_email.short_description = "Email"
    
    def instructor_phone(self, obj):
        return obj.instructor.phone_number or "N/A"
    instructor_phone.short_description = "Phone"
    
    def has_cv(self, obj):
        if obj.instructor.cv_file:
            return format_html('<a href="{}" target="_blank" style="color: green;">✓ Yes</a>', obj.instructor.cv_file.url)
        return format_html('<span style="color: red;">✗ No</span>')
    has_cv.short_description = "CV"
    
    def instructor_details(self, obj):
        """Display instructor details including CV and phone"""
        details = []
        details.append(f"<strong>Email:</strong> {obj.instructor.email}")
        if obj.instructor.phone_number:
            details.append(f"<strong>Phone:</strong> {obj.instructor.phone_number}")
        else:
            details.append(f"<strong>Phone:</strong> <span style='color: red;'>Not provided</span>")
        
        if obj.instructor.cv_file:
            details.append(f"<strong>CV:</strong> <a href='{obj.instructor.cv_file.url}' target='_blank'>View CV</a>")
        else:
            details.append(f"<strong>CV:</strong> <span style='color: red;'>Not uploaded</span>")
        
        return format_html("<br>".join(details))
    instructor_details.short_description = "Contact & Documents"
    
    def approve_button(self, obj):
        if not obj.is_reviewed:
            return format_html(
                '<a class="button" href="{}" style="background-color: #417690; color: white; padding: 5px 10px; text-decoration: none; border-radius: 3px;">Approve & Grant Permission</a>',
                f"/admin/users/customuser/{obj.instructor.id}/change/"
            )
        return format_html('<span style="color: green;">✓ Reviewed</span>')
    approve_button.short_description = "Actions"
    
    def approve_instructors(self, request, queryset):
        """Approve selected instructors and grant course creation permission"""
        count = 0
        for notification in queryset.filter(is_reviewed=False):
            notification.instructor.can_create_courses = True
            notification.instructor.save()
            notification.is_reviewed = True
            notification.reviewed_by = request.user
            notification.reviewed_at = timezone.now()
            notification.save()
            count += 1
        self.message_user(request, f"Approved {count} instructor(s) and granted course creation permission.")
    approve_instructors.short_description = "Approve selected instructors and grant permission"
    
    def mark_as_reviewed(self, request, queryset):
        """Mark selected notifications as reviewed without granting permission"""
        count = queryset.filter(is_reviewed=False).update(
            is_reviewed=True,
            reviewed_by=request.user,
            reviewed_at=timezone.now()
        )
        self.message_user(request, f"Marked {count} notification(s) as reviewed.")
    mark_as_reviewed.short_description = "Mark as reviewed (without granting permission)"
    
    def save_model(self, request, obj, form, change):
        # If marking as reviewed, set reviewed_by and reviewed_at
        if obj.is_reviewed and not obj.reviewed_by:
            obj.reviewed_by = request.user
            obj.reviewed_at = timezone.now()
        
        # Save the notification first
        super().save_model(request, obj, form, change)
        
        # Update the instructor's can_create_courses field if it was changed
        if 'can_create_courses' in form.cleaned_data:
            can_create_courses = form.cleaned_data['can_create_courses']
            if obj.instructor.can_create_courses != can_create_courses:
                obj.instructor.can_create_courses = can_create_courses
                obj.instructor.save()
    
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        unreviewed_count = InstructorSignInNotification.objects.filter(is_reviewed=False).count()
        extra_context['unreviewed_count'] = unreviewed_count
        if unreviewed_count > 0:
            self.message_user(
                request,
                f"You have {unreviewed_count} unreviewed instructor sign-in notification(s).",
                level='warning'
            )
        return super().changelist_view(request, extra_context=extra_context)
