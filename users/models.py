from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings


class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", _("Admin")
        INSTRUCTOR = "instructor", _("Instructor")
        STUDENT = "student", _("Student")
        PARENT = "parent", _("Parent")

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
    )
    can_create_courses = models.BooleanField(
        default=False,
        help_text="Allow this instructor to create courses. Only admins can grant this permission."
    )
    cv_file = models.FileField(
        upload_to="instructor_cvs/%Y/%m/%d",
        null=True,
        blank=True,
        help_text="CV file (PDF or Word document). Required for instructors.",
        verbose_name="CV/Resume"
    )
    phone_number = models.CharField(
        max_length=15,
        null=True,
        blank=True,
        unique=True,
        help_text="Phone number starting with 05 and at least 10 characters. Required for instructors. Each phone number can only be used by one account.",
        verbose_name="Phone Number"
    )

    def is_admin(self):
        return self.role == self.Role.ADMIN

    def is_instructor(self):
        return self.role == self.Role.INSTRUCTOR

    def is_student(self):
        return self.role == self.Role.STUDENT

    def is_parent(self):
        return self.role == self.Role.PARENT

    def clean(self):
        """Validate phone number uniqueness"""
        super().clean()
        if self.phone_number:
            # Check for duplicate phone numbers (case-insensitive, excluding self)
            existing_user = CustomUser.objects.filter(
                phone_number__iexact=self.phone_number
            ).exclude(pk=self.pk if self.pk else None).first()
            
            if existing_user:
                raise ValidationError({
                    'phone_number': 'This phone number is already registered to another account.'
                })

    def save(self, *args, **kwargs):
        """Override save to run clean validation"""
        # Only run full_clean if not in a bulk operation
        if not kwargs.get('bulk', False):
            self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.username} ({self.role})"


class UserProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    avatar = models.ImageField(
        upload_to="avatars/%y/%m/%d",
        default="images/default-avatar.jpg",
        null=True,
        blank=True,
    )

    @property
    def avatar_url(self):
        if self.avatar:  # If an avatar is uploaded
            return self.avatar.url
        return "/images/default-avatar.jpg"


class StudentParentLink(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='parent_links',
        limit_choices_to={'role': 'student'}
    )
    parent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='student_links',
        limit_choices_to={'role': 'parent'}
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'parent')

    def __str__(self):
        return f"{self.parent.username} -> {self.student.username}"


class ParentLinkRequest(models.Model):
    """
    Request from parent to link with student account.
    Requires admin approval - student does not receive notification.
    """
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending Admin Approval'
        ACCEPTED = 'accepted', 'Approved by Admin'
        REJECTED = 'rejected', 'Rejected by Admin'
    
    parent = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='parent_link_requests_sent',
        limit_choices_to={'role': CustomUser.Role.PARENT},
        help_text="The parent requesting to link with the student"
    )
    student = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='parent_link_requests_received',
        limit_choices_to={'role': CustomUser.Role.STUDENT},
        help_text="The student account to link with"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Status of the link request - requires admin approval"
    )
    message = models.TextField(
        blank=True,
        help_text="Optional message from parent (for admin review)"
    )
    requested_at = models.DateTimeField(auto_now_add=True, db_index=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_parent_link_requests',
        limit_choices_to={'role': CustomUser.Role.ADMIN},
        help_text="Admin who reviewed this request"
    )

    class Meta:
        ordering = ['-requested_at']
        unique_together = ('parent', 'student')
        verbose_name = "Parent Link Request"
        verbose_name_plural = "Parent Link Requests"
        indexes = [
            models.Index(fields=['status', '-requested_at']),
            models.Index(fields=['student', 'status']),
            models.Index(fields=['parent', 'status']),
        ]

    def __str__(self):
        return f"{self.parent.username} → {self.student.username} ({self.get_status_display()})"
    
    def clean(self):
        """Validate the link request"""
        if self.parent_id and self.student_id:
            # Prevent self-linking
            if self.parent_id == self.student_id:
                raise ValidationError('Parent and student cannot be the same user.')
            
            # Only check if already linked if status is not ACCEPTED
            # (If ACCEPTED, the link is supposed to exist)
            if self.status != self.Status.ACCEPTED:
                if StudentParentLink.objects.filter(
                    parent_id=self.parent_id,
                    student_id=self.student_id
                ).exists():
                    raise ValidationError('These accounts are already linked.')
    
    def save(self, *args, **kwargs):
        """Override save to add validation"""
        # Skip validation if validate=False is passed
        validate = kwargs.pop('validate', True)
        if validate:
            self.full_clean()
        super().save(*args, **kwargs)
    
    def approve_by_admin(self, admin_user):
        """
        Admin approves the request - creates the link immediately
        """
        from django.utils import timezone
        from django.db import transaction
        
        if self.status != self.Status.PENDING:
            raise ValueError(f"Cannot approve request with status '{self.status}'")
        
        with transaction.atomic():
            # Check if link already exists
            link_exists = StudentParentLink.objects.filter(
                parent=self.parent,
                student=self.student
            ).exists()
            
            # Create the link if it doesn't exist
            if not link_exists:
                StudentParentLink.objects.create(
                    parent=self.parent,
                    student=self.student
                )
            
            # Update request status (skip validation since link might already exist)
            self.status = self.Status.ACCEPTED
            self.reviewed_by = admin_user
            self.responded_at = timezone.now()
            # Use save(validate=False) to skip the clean() validation that checks for existing links
            self.save(validate=False)
    
    def reject_by_admin(self, admin_user):
        """
        Admin rejects the request
        """
        from django.utils import timezone
        
        if self.status != self.Status.PENDING:
            raise ValueError(f"Cannot reject request with status '{self.status}'")
        
        self.status = self.Status.REJECTED
        self.reviewed_by = admin_user
        self.responded_at = timezone.now()
        self.save()
    
    @property
    def is_pending(self):
        """Check if request is pending"""
        return self.status == self.Status.PENDING
    
    @property
    def is_accepted(self):
        """Check if request is accepted"""
        return self.status == self.Status.ACCEPTED


class InstructorSignInNotification(models.Model):
    """Track instructor sign-ins for admin notification"""
    instructor = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='sign_in_notifications',
        limit_choices_to={'role': CustomUser.Role.INSTRUCTOR}
    )
    sign_in_time = models.DateTimeField(auto_now_add=True)
    is_reviewed = models.BooleanField(
        default=False,
        help_text="Mark as reviewed after admin has checked this instructor"
    )
    reviewed_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_notifications',
        limit_choices_to={'role': CustomUser.Role.ADMIN}
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, help_text="Admin notes about this instructor")

    class Meta:
        ordering = ['-sign_in_time']
        verbose_name = "Instructor Sign-In Notification"
        verbose_name_plural = "Instructor Sign-In Notifications"

    def __str__(self):
        return f"{self.instructor.username} - {self.sign_in_time.strftime('%Y-%m-%d %H:%M')}"
