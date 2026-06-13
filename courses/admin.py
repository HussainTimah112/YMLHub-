from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from quizzes.models import Quiz

from .models import (
    Assignment,
    AssignmentSubmission,
    CodeChallenge,
    CodeChallengeAttempt,
    CodePhrase,
    Course,
    CourseBadge,
    CourseCategory,
    CourseMaterial,
    CourseMessage,
    CourseNotification,
    CourseQuiz,
    CourseReview,
    CourseVideo,
    Enrollment,
    Lesson,
    LessonQuiz,
    LessonQuizOption,
    LessonQuizQuestion,
    LessonQuizResponse,
    PlatformQuiz,
    QuizOption,
    QuizQuestion,
    QuizResponse,
    StudentBadge,
    Wishlist,
)


# Custom form to exclude instructor from visible fields
class CourseAdminForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = [
            "title",
            "description",
            "language",
            "instructor",
            "category",
            "status",
            "thumbnail",
            "duration",
            "level",
            "learning_points",
        ]

    def clean_title(self):
        title = self.cleaned_data.get('title')
        if title:
            # Check for duplicate course titles (case-insensitive)
            queryset = Course.objects.filter(title__iexact=title)
            
            # If editing an existing course, exclude it from the check
            if self.instance and self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)
            
            if queryset.exists():
                raise ValidationError(
                    "A course with this name already exists. Please choose a different name."
                )
        return title

    def save(self, commit=True):
        course = super().save(commit=False)
        if not hasattr(course, "instructor"):
            course.instructor = self.request.user
        if commit:
            course.save()
        return course


### Inlines for Quiz and Assignment inside LessonAdmin
class QuizInline(admin.TabularInline):  # Use StackedInline for more space
    model = Quiz
    extra = 1  # Number of empty forms displayed
    fields = ["title", "description", "answer"]


class LessonQuizInline(admin.TabularInline):
    """Inline for LessonQuiz in LessonAdmin"""
    model = LessonQuiz
    extra = 1
    fields = ["title", "description", "time_limit_minutes", "is_active"]
    show_change_link = True


class LessonQuizQuestionInline(admin.TabularInline):
    """Inline for LessonQuizQuestion in LessonQuizAdmin"""
    model = LessonQuizQuestion
    extra = 1
    fields = ["question_text", "question_type", "correct_answer", "points", "order"]
    show_change_link = True


class LessonQuizOptionInline(admin.TabularInline):
    """Inline for LessonQuizOption in LessonQuizQuestionAdmin"""
    model = LessonQuizOption
    extra = 2
    fields = ["option_text", "option_letter", "order"]


class AssignmentInline(admin.TabularInline):
    model = Assignment
    extra = 1
    fields = ["title", "instructions", "due_date"]


### Inline for Lesson inside CourseAdmin
class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 1
    exclude = ["instructor"]  # Hide instructor field


### Course Admin (With Lessons Inline)
class CourseAdmin(admin.ModelAdmin):
    form = CourseAdminForm
    list_display = ["title", "instructor", "language", "created_at"]
    exclude = ["instructor"]
    list_filter = ["language"]
    search_fields = ["title", "instructor__username"]
    inlines = [LessonInline]  # Show Lessons inside CourseAdmin

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.request = request  # Pass request to form
        return form

    def get_queryset(self, request):
        """Admins see all courses, instructors see only their own."""
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(instructor=request.user)


### Lesson Admin (With Quizzes and Assignments Inline)
class LessonAdmin(admin.ModelAdmin):
    list_display = ["title", "course", "created_at"]
    exclude = ["instructor"]
    inlines = [QuizInline, LessonQuizInline, AssignmentInline]  # Show Quiz, LessonQuiz & Assignment inside Lesson

    def get_queryset(self, request):
        """Admins see all lessons, instructors see only their own."""
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(course__instructor=request.user)


class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["student", "course", "enrolled_at", "progress", "completed"]
    readonly_fields = ["student", "course", "enrolled_at", "progress", "completed"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        # Allow superusers and admin role users to delete enrollments (needed for user deletion)
        if request.user.is_superuser:
            return True
        # Import here to avoid circular imports
        from users.models import CustomUser
        if request.user.is_staff and hasattr(request.user, 'role'):
            return request.user.role == CustomUser.Role.ADMIN
        return False


class AssignmentAdmin(admin.ModelAdmin):
    list_display = ["title", "lesson", "due_date", "max_score"]


@admin.register(CourseCategory)
class CourseCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)


class CourseReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "course", "user", "rating", "created_at")
    search_fields = ("course__name", "user__username")
    list_filter = ("rating", "created_at")


@admin.register(AssignmentSubmission)
class AssignmentSubmissionAdmin(admin.ModelAdmin):
    list_display = ("assignment", "student", "submitted_at", "score")
    list_filter = ("assignment", "score", "is_reviewed")
    search_fields = ("student__username", "assignment__title")

    def get_readonly_fields(self, request, obj=None):
        if obj:  # editing an existing submission
            return ("assignment", "student")
        return ()


### LessonQuiz Admin
class LessonQuizAdmin(admin.ModelAdmin):
    list_display = ["title", "lesson", "time_limit_minutes", "is_active", "created_at"]
    list_filter = ["is_active", "created_at"]
    search_fields = ["title", "lesson__title"]
    inlines = [LessonQuizQuestionInline]

    def get_queryset(self, request):
        """Admins see all lesson quizzes, instructors see only their own."""
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(lesson__course__instructor=request.user)


### LessonQuizQuestion Admin
class LessonQuizQuestionAdmin(admin.ModelAdmin):
    list_display = ["question_text", "quiz", "question_type", "points", "order"]
    list_filter = ["question_type", "quiz"]
    search_fields = ["question_text", "quiz__title"]
    inlines = [LessonQuizOptionInline]
    ordering = ["quiz", "order"]


### LessonQuizResponse Admin
class LessonQuizResponseAdmin(admin.ModelAdmin):
    list_display = ["student", "quiz", "question", "is_correct", "points_earned", "submitted_at"]
    list_filter = ["is_correct", "submitted_at", "quiz"]
    search_fields = ["student__username", "quiz__title"]
    readonly_fields = ["submitted_at"]


# Register models
admin.site.register(Course, CourseAdmin)
admin.site.register(Enrollment, EnrollmentAdmin)
admin.site.register(Lesson, LessonAdmin)
admin.site.register(Assignment, AssignmentAdmin)
admin.site.register(CourseReview, CourseReviewAdmin)
admin.site.register(CourseMaterial)
admin.site.register(CourseVideo)
admin.site.register(Wishlist)
admin.site.register(CourseBadge)
admin.site.register(CourseQuiz)
admin.site.register(StudentBadge)
admin.site.register(CourseMessage)
admin.site.register(PlatformQuiz)
admin.site.register(QuizQuestion)
admin.site.register(QuizOption)
admin.site.register(QuizResponse)
admin.site.register(CourseNotification)
admin.site.register(LessonQuiz, LessonQuizAdmin)
admin.site.register(LessonQuizQuestion, LessonQuizQuestionAdmin)
admin.site.register(LessonQuizOption)
admin.site.register(LessonQuizResponse, LessonQuizResponseAdmin)
admin.site.register(CodeChallenge)
admin.site.register(CodePhrase)
admin.site.register(CodeChallengeAttempt)
