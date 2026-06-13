from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Avg, Count
from django_ckeditor_5.fields import CKEditor5Field

LANGUAGE_CHOICES = [
    ("en", "English"),
    ("ar", "Arabic"),
]


class CourseCategory(models.Model):
    name = models.CharField(max_length=255, unique=True)

    def __str__(self):
        return self.name


class Course(models.Model):
    DURATION_CHOICES = [
        ("1_day", "1 Day"),
        ("3_days", "3 Days"),
        ("1_week", "1 Week"),
        ("2_weeks", "2 Weeks"),
        ("4_weeks", "4 Weeks"),
        ("8_weeks", "8 Weeks"),
        ("12_weeks", "12 Weeks"),
    ]

    LEVEL_CHOICES = [
        ("beginner", "Beginner"),
        ("intermediate", "Intermediate"),
        ("advanced", "Advanced"),
    ]

    title = models.CharField(
        max_length=255,
        help_text="Enter the course title (max 255 characters).",
        verbose_name="Course Title",
    )
    description = models.TextField(help_text="Provide a detailed course description.")
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        limit_choices_to={"role__in": ["admin", "instructor"]},
        help_text="Select the instructor for this course. Only admins and instructors are allowed.",
        verbose_name="Instructor",
    )
    category = models.ForeignKey(
        CourseCategory,
        on_delete=models.SET_NULL,
        null=True,
        help_text="Select the category this course belongs to (e.g., JavaScript, React, Python, Flutter, Node, Unity).",
        verbose_name="Course Category",
    )
    language = models.CharField(
        max_length=50,
        choices=LANGUAGE_CHOICES,
        default="en",
        help_text="Specify the course language. Default is Arabic.",
    )
    created_at = models.DateTimeField(
        auto_now_add=True, help_text="The date and time when the course was created."
    )
    status = models.CharField(
        max_length=20,
        choices=[("Active", "Active"), ("Archived", "Archived")],
        default="Active",
        help_text="Set the course status.",
    )
    thumbnail = models.ImageField(
        upload_to="course_thumbnails/",
        blank=True,
        null=True,
        help_text="Upload a thumbnail image for the course.",
    )
    duration = models.CharField(
        max_length=10,
        choices=DURATION_CHOICES,
        blank=True,
        null=True,
        help_text="Select the total duration of the course (e.g., 1 Day, 1 Week, 4 Weeks).",
        verbose_name="Course Duration",
    )
    level = models.CharField(
        max_length=15,
        choices=LEVEL_CHOICES,
        default="beginner",
        help_text="Select the difficulty level of the course.",
        verbose_name="Course Level",
    )
    learning_points = models.TextField(
        help_text="Enter key learning points separated by semicolons (;). Example: Learn Python basics; Understand OOP; Work with Django",
        verbose_name="Learning Points",
    )
    learning_points_count = models.IntegerField(
        default=10,
        help_text="Number of learning points (between 10 and 100).",
        verbose_name="Learning Points Count",
        validators=[MinValueValidator(10), MaxValueValidator(100)],
    )

    def __str__(self):
        return self.title

    @property
    def thumbnail_url(self):
        if self.thumbnail:  # If an thumbnail is uploaded
            return self.thumbnail.url
        return "/static/images/istockphoto-1399506394-612x612.jpg"

    @property
    def rating(self):
        """Returns the average rating of the course."""
        return self.reviews.aggregate(avg_rating=Avg("rating"))["avg_rating"] or 0

    @property
    def review_count(self):
        """Returns the total number of reviews for the course."""
        return self.reviews.aggregate(count=Count("id"))["count"]
    
    def get_rating_breakdown(self):
        """Returns a list of rating breakdowns sorted by rating (5 to 1)"""
        breakdown = []
        for rating in range(5, 0, -1):  # 5, 4, 3, 2, 1
            count = self.reviews.filter(rating=rating).count()
            breakdown.append({
                'rating': rating,
                'count': count,
                'percentage': round((count / self.review_count * 100) if self.review_count > 0 else 0, 1)
            })
        return breakdown
    
    def get_first_lesson(self):
        """Get the first lesson for course preview"""
        return self.lessons.order_by('created_at').first()


class CourseReview(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(
        choices=[(i, f"{i} Stars") for i in range(1, 6)]
    )
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review by {self.user.username} - {self.rating} Stars"


class CourseMaterial(models.Model):
    """Model to store course materials (Word docs, PDFs, etc.)"""
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="materials",
        help_text="The course this material belongs to.",
    )
    file = models.FileField(
        upload_to="course_materials/",
        help_text="Upload Word (.doc, .docx) or PDF (.pdf) files.",
    )
    title = models.CharField(
        max_length=255,
        help_text="A descriptive title for this material.",
        verbose_name="Material Title",
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text="Optional description of the material.",
    )
    uploaded_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When this material was uploaded.",
    )

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = "Course Material"
        verbose_name_plural = "Course Materials"

    def __str__(self):
        return f"{self.title} - {self.course.title}"

    @property
    def file_extension(self):
        """Get the file extension"""
        if self.file:
            return self.file.name.split('.')[-1].lower()
        return None

    @property
    def is_pdf(self):
        """Check if file is a PDF"""
        return self.file_extension == 'pdf'

    @property
    def is_word(self):
        """Check if file is a Word document"""
        return self.file_extension in ['doc', 'docx']


class CourseBadge(models.Model):
    """Badge awarded to students upon course completion"""
    course = models.OneToOneField(
        Course,
        on_delete=models.CASCADE,
        related_name="badge",
        help_text="The course this badge is awarded for.",
    )
    name = models.CharField(
        max_length=255,
        help_text="Badge name (e.g., 'Python Master', 'JavaScript Expert')",
        verbose_name="Badge Name",
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text="Description of what this badge represents.",
    )
    icon = models.CharField(
        max_length=100,
        default="award",
        help_text="Icon name (e.g., 'award', 'star', 'trophy')",
    )
    color = models.CharField(
        max_length=20,
        default="gold",
        help_text="Badge color (e.g., 'gold', 'silver', 'bronze', 'blue')",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Course Badge"
        verbose_name_plural = "Course Badges"

    def __str__(self):
        return f"{self.name} - {self.course.title}"


class CourseQuiz(models.Model):
    """Google Forms quiz for courses (instructor-only, time-limited)"""
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="course_quizzes",
        help_text="The course this quiz belongs to.",
    )
    title = models.CharField(
        max_length=255,
        help_text="Quiz title",
        verbose_name="Quiz Title",
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text="Quiz description or instructions.",
    )
    google_form_url = models.URLField(
        help_text="Google Forms embed URL or link",
        verbose_name="Google Form URL",
    )
    time_limit_minutes = models.PositiveIntegerField(
        default=30,
        help_text="Time limit in minutes for completing the quiz",
        verbose_name="Time Limit (minutes)",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Whether this quiz is currently active",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Course Quiz"
        verbose_name_plural = "Course Quizzes"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} - {self.course.title}"

    def get_embed_url(self):
        """Convert Google Forms URL to embed format"""
        url = self.google_form_url
        # If it's already an embed URL, return as is
        if '/viewform?usp=pp_url' in url or '/viewform?embedded=true' in url:
            return url
        # Convert regular form URL to embed URL
        if '/forms/d/' in url:
            form_id = url.split('/forms/d/')[1].split('/')[0]
            return f"https://docs.google.com/forms/d/e/{form_id}/viewform?embedded=true"
        return url


class StudentBadge(models.Model):
    """Tracks badges earned by students"""
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="earned_badges",
        limit_choices_to={"role": "student"},
    )
    badge = models.ForeignKey(
        CourseBadge,
        on_delete=models.CASCADE,
        related_name="student_badges",
    )
    earned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "badge")
        verbose_name = "Student Badge"
        verbose_name_plural = "Student Badges"
        ordering = ["-earned_at"]

    def __str__(self):
        return f"{self.student.username} - {self.badge.name}"


class CourseVideo(models.Model):
    """Model to store course videos"""
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="videos",
        help_text="The course this video belongs to.",
    )
    video_file = models.FileField(
        upload_to="course_videos/",
        blank=True,
        null=True,
        help_text="Upload a video file (MP4, AVI, MOV, etc.).",
    )
    video_url = models.URLField(
        blank=True,
        null=True,
        help_text="Or provide a video URL (YouTube, Vimeo, etc.).",
    )
    title = models.CharField(
        max_length=255,
        help_text="A descriptive title for this video.",
        verbose_name="Video Title",
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text="Optional description of the video.",
    )
    uploaded_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When this video was uploaded.",
    )

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = "Course Video"
        verbose_name_plural = "Course Videos"

    def __str__(self):
        return f"{self.title} - {self.course.title}"

    def clean(self):
        """Ensure either video_file or video_url is provided"""
        from django.core.exceptions import ValidationError
        if not self.video_file and not self.video_url:
            raise ValidationError("Either a video file or video URL must be provided.")
    
    def get_embed_url(self):
        """Convert YouTube/Vimeo URLs to embed format"""
        if not self.video_url:
            return None
        
        url = self.video_url
        # Handle YouTube URLs
        if 'youtube.com' in url or 'youtu.be' in url:
            if 'embed' in url:
                return url
            elif 'youtu.be' in url:
                video_id = url.split('/')[-1].split('?')[0]
                return f"https://www.youtube.com/embed/{video_id}"
            elif 'watch?v=' in url:
                video_id = url.split('watch?v=')[1].split('&')[0]
                return f"https://www.youtube.com/embed/{video_id}"
        # Handle Vimeo URLs
        elif 'vimeo.com' in url:
            if 'player' in url:
                return url
            else:
                video_id = url.split('/')[-1].split('?')[0]
                return f"https://player.vimeo.com/video/{video_id}"
        
        return url


class Enrollment(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        limit_choices_to={"role": "student"},
        help_text="Select the student enrolling in this course.",
        verbose_name="Enrolled Student",
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, help_text="Choose the course for enrollment."
    )
    enrolled_at = models.DateTimeField(
        auto_now_add=True,
        help_text="The date and time when the student enrolled in the course.",
        verbose_name="Enrollment Date",
    )
    progress = models.FloatField(
        default=0.0,
        help_text="Track the student's progress as a percentage (0.0 - 100.0).",
        verbose_name="Course Progress",
    )
    completed = models.BooleanField(
        default=False,
        help_text="Indicates whether the student has completed the course.",
        verbose_name="Completed",
    )

    class Meta:
        unique_together = ("student", "course")
        verbose_name = "Course Enrollment"
        verbose_name_plural = "Course Enrollments"

    def __str__(self):
        return f"{self.student.username} - {self.course.title}"
    
    def calculate_progress(self):
        """Calculate course completion percentage based on completed lessons"""
        # Import here to avoid circular import
        from courses.models import Lesson, LessonProgress
        total_lessons = Lesson.objects.filter(course=self.course).count()
        if total_lessons == 0:
            self.progress = 0.0
            self.save()
            return 0.0
        
        completed_lessons = LessonProgress.objects.filter(
            student=self.student,
            lesson__course=self.course,
            completed=True
        ).count()
        
        progress_percentage = (completed_lessons / total_lessons) * 100
        self.progress = round(progress_percentage, 2)
        self.save()
        return self.progress


class Lesson(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="lessons",
        help_text="Select the course this lesson belongs to.",
        verbose_name="Course",
    )
    title = models.CharField(
        max_length=255,
        help_text="Enter the lesson title (max 255 characters).",
        verbose_name="Lesson Title",
    )
    content = models.TextField(
        help_text="One paragraph of lesson content.",
        verbose_name="Lesson Content",
    )
    code_snippets = models.TextField(
        blank=True,
        null=True,
        help_text="Code snippets. Use HTML &lt;pre&gt;&lt;code&gt; tags for formatting.",
        verbose_name="Code Snippets",
    )
    code_functionality = models.TextField(
        blank=True,
        null=True,
        help_text="Explanation of what the code does and how it works.",
        verbose_name="Code Functionality/Explanation",
    )
    # Video: either URL (YouTube) or local file
    video_url = models.URLField(
        blank=True, 
        null=True, 
        help_text="YouTube or video link (optional if video file is uploaded)."
    )
    video_file = models.FileField(
        upload_to="lesson_videos/",
        blank=True,
        null=True,
        help_text="Upload a video file (optional if video URL is provided).",
        verbose_name="Video File",
    )
    # Optional PDF download
    pdf_download = models.FileField(
        upload_to="lesson_pdfs/",
        blank=True,
        null=True,
        help_text="Optional PDF file for download.",
        verbose_name="PDF Download",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="The date and time when the lesson was created.",
        verbose_name="Created At",
    )
    
    def clean(self):
        """Video is now optional - no validation required"""
        # Video field is optional, so no validation needed
        pass

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = "Course Lesson"
        verbose_name_plural = "Course Lessons"

    @property
    def pdf_url(self):
        """Get PDF download URL if available"""
        if self.pdf_download:
            return self.pdf_download.url
        return None
    
    def get_video_embed_url(self):
        """Convert YouTube URLs to embed format, or return video file URL"""
        if self.video_url:
            url = self.video_url
            # Handle YouTube URLs
            if 'youtube.com' in url or 'youtu.be' in url:
                if 'embed' in url:
                    return url
                elif 'youtu.be' in url:
                    video_id = url.split('/')[-1].split('?')[0]
                    return f"https://www.youtube.com/embed/{video_id}"
                elif 'watch?v=' in url:
                    video_id = url.split('watch?v=')[1].split('&')[0]
                    return f"https://www.youtube.com/embed/{video_id}"
            return url
        elif self.video_file:
            return self.video_file.url
        return None

    def __str__(self):
        return f"{self.course.title} - {self.title}"


class LessonProgress(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lesson_progress",
    )
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    last_accessed = models.DateTimeField(auto_now=True, help_text="Last time student accessed this lesson")

    class Meta:
        ordering = ["-last_accessed"]
        unique_together = ("student", "lesson")

    def __str__(self):
        return f"{self.student.username} - {self.lesson.title} - {'Completed' if self.completed else 'In Progress'}"


class Assignment(models.Model):
    ASSIGNMENT_TYPES = [
        ('file_upload', 'File Upload'),
        ('quiz', 'Multiple Choice Quiz'),
    ]
    
    lesson = models.OneToOneField(
        Lesson,
        on_delete=models.CASCADE,
        related_name="assignment",
        help_text="Select the lesson this assignment belongs to.",
        verbose_name="Lesson",
    )
    title = models.CharField(
        max_length=255,
        help_text="Enter the assignment title (max 255 characters).",
        verbose_name="Assignment Title",
    )
    assignment_type = models.CharField(
        max_length=20,
        choices=ASSIGNMENT_TYPES,
        default='file_upload',
        help_text="Type of assignment: file upload or quiz",
        verbose_name="Assignment Type",
    )
    instructions = CKEditor5Field(
        help_text="Provide detailed instructions for completing the assignment.",
        verbose_name="Assignment Instructions",
        blank=True,
        null=True,
    )
    instructor_pdf = models.FileField(
        upload_to="assignment-pdfs/",
        blank=True,
        null=True,
        help_text="PDF file from instructor (optional)",
        verbose_name="Instructor PDF",
    )
    quiz = models.ForeignKey(
        'LessonQuiz',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="assignment_quizzes",
        help_text="Multiple choice quiz for this assignment (if assignment type is quiz)",
        verbose_name="Assignment Quiz",
    )
    due_date = models.DateTimeField(
        help_text="Specify the due date and time for this assignment.",
        verbose_name="Due Date",
    )
    max_score = models.PositiveIntegerField(
        default=100,
        help_text="Set the maximum score a student can achieve in this assignment.",
        verbose_name="Maximum Score",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="The date and time when the assignment was created.",
        verbose_name="Created At",
    )

    def __str__(self):
        return f"Assignment: {self.title} (Lesson: {self.lesson.title})"

    class Meta:
        verbose_name = "Assignment"
        verbose_name_plural = "Assignments"


class Wishlist(models.Model):
    """Model to store student wishlist (courses saved for later)"""
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wishlist",
        limit_choices_to={"role": "student"},
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "course")
        ordering = ["-added_at"]
        verbose_name = "Wishlist Item"
        verbose_name_plural = "Wishlist Items"

    def __str__(self):
        return f"{self.student.username} - {self.course.title}"


class AssignmentSubmission(models.Model):
    assignment = models.ForeignKey(
        Assignment, on_delete=models.CASCADE, related_name="submissions"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="assignment_submissions",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    attachment = models.FileField(
        upload_to="assignment-submissions/", help_text="file upload for submission"
    )
    score = models.PositiveIntegerField(
        blank=False, null=True, help_text="Score given by the teacher"
    )
    feedback = models.TextField(
        blank=True, null=True, help_text="Optional feedback from teacher"
    )
    is_reviewed = models.BooleanField(default=False)

    class Meta:
        unique_together = ("assignment", "student")
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.student} - {self.assignment.title}"


class CourseMessage(models.Model):
    """Model for messaging between instructors and students within a course, or between parents and children"""
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="messages",
        null=True,
        blank=True,
        help_text="The course this message is related to. Null for parent-child messages.",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
        help_text="The user who sent this message.",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_messages",
        help_text="The user who receives this message.",
    )
    subject = models.CharField(
        max_length=255,
        help_text="Message subject or title.",
        verbose_name="Subject",
    )
    message = models.TextField(
        help_text="The message content.",
        verbose_name="Message",
    )
    attachment = models.FileField(
        upload_to="message_attachments/",
        blank=True,
        null=True,
        help_text="Optional file attachment (PDF, Word, images, etc.).",
        verbose_name="Attachment",
    )
    link = models.URLField(
        blank=True,
        null=True,
        help_text="Optional link to share (e.g., Google Docs, external resources).",
        verbose_name="Link",
    )
    is_read = models.BooleanField(
        default=False,
        help_text="Whether the recipient has read this message.",
        verbose_name="Read",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When this message was sent.",
        verbose_name="Sent At",
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Course Message"
        verbose_name_plural = "Course Messages"

    def __str__(self):
        return f"{self.sender.username} → {self.recipient.username}: {self.subject}"


class PlatformQuiz(models.Model):
    """In-platform quiz created by instructor (not Google Forms)"""
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="platform_quizzes",
        help_text="The course this quiz belongs to.",
    )
    title = models.CharField(
        max_length=255,
        help_text="Quiz title",
        verbose_name="Quiz Title",
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text="Quiz description or instructions.",
    )
    time_limit_minutes = models.PositiveIntegerField(
        default=30,
        help_text="Time limit in minutes for completing the quiz",
        verbose_name="Time Limit (minutes)",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Whether this quiz is currently active",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Platform Quiz"
        verbose_name_plural = "Platform Quizzes"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} - {self.course.title}"


class QuizQuestion(models.Model):
    """Questions for platform quizzes"""
    QUESTION_TYPES = [
        ('multiple_choice', 'Multiple Choice'),
        ('fill_in_blank', 'Fill in the Blank'),
    ]
    
    quiz = models.ForeignKey(
        PlatformQuiz,
        on_delete=models.CASCADE,
        related_name="questions",
        help_text="The quiz this question belongs to.",
    )
    question_text = models.TextField(
        help_text="The question text",
        verbose_name="Question",
    )
    question_type = models.CharField(
        max_length=20,
        choices=QUESTION_TYPES,
        default='multiple_choice',
        help_text="Type of question",
    )
    # For multiple choice: store options as JSON or separate model
    # For fill in blank: store correct answer(s)
    correct_answer = models.TextField(
        help_text="Correct answer(s). For multiple choice, use option letter (A, B, C, D). For fill in blank, use the exact answer or comma-separated acceptable answers.",
    )
    points = models.PositiveIntegerField(
        default=1,
        help_text="Points awarded for correct answer",
    )
    order = models.PositiveIntegerField(
        default=0,
        help_text="Order of question in quiz",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'created_at']
        verbose_name = "Quiz Question"
        verbose_name_plural = "Quiz Questions"

    def __str__(self):
        return f"{self.quiz.title} - Q{self.order + 1}"


class QuizOption(models.Model):
    """Options for multiple choice questions"""
    question = models.ForeignKey(
        QuizQuestion,
        on_delete=models.CASCADE,
        related_name="options",
        help_text="The question this option belongs to.",
    )
    option_text = models.CharField(
        max_length=500,
        help_text="The option text",
    )
    option_letter = models.CharField(
        max_length=1,
        help_text="Option letter (A, B, C, D, etc.)",
    )
    order = models.PositiveIntegerField(
        default=0,
        help_text="Order of option",
    )

    class Meta:
        ordering = ['order']
        verbose_name = "Quiz Option"
        verbose_name_plural = "Quiz Options"

    def __str__(self):
        return f"{self.question.quiz.title} - Q{self.question.order + 1} - {self.option_letter}"


class QuizResponse(models.Model):
    """Student responses to platform quizzes"""
    quiz = models.ForeignKey(
        PlatformQuiz,
        on_delete=models.CASCADE,
        related_name="responses",
        help_text="The quiz this response is for.",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_responses",
        limit_choices_to={"role": "student"},
        help_text="The student who submitted this response.",
    )
    question = models.ForeignKey(
        QuizQuestion,
        on_delete=models.CASCADE,
        related_name="responses",
        help_text="The question this response is for.",
    )
    answer = models.TextField(
        help_text="Student's answer",
    )
    is_correct = models.BooleanField(
        default=False,
        help_text="Whether the answer is correct",
    )
    points_earned = models.PositiveIntegerField(
        default=0,
        help_text="Points earned for this answer",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']
        verbose_name = "Quiz Response"
        verbose_name_plural = "Quiz Responses"
        unique_together = ('quiz', 'student', 'question')

    def __str__(self):
        return f"{self.student.username} - {self.quiz.title} - Q{self.question.order + 1}"


class LessonQuiz(models.Model):
    """Quiz linked to a lesson (similar to PlatformQuiz but for lessons)"""
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="lesson_quizzes",
        help_text="The lesson this quiz belongs to.",
    )
    title = models.CharField(
        max_length=255,
        help_text="Quiz title",
        verbose_name="Quiz Title",
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text="Quiz description or instructions.",
    )
    time_limit_minutes = models.PositiveIntegerField(
        default=30,
        help_text="Time limit in minutes for completing the quiz",
        verbose_name="Time Limit (minutes)",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Whether this quiz is currently active",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Lesson Quiz"
        verbose_name_plural = "Lesson Quizzes"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} - {self.lesson.title}"


class LessonQuizQuestion(models.Model):
    """Questions for lesson quizzes"""
    QUESTION_TYPES = [
        ('multiple_choice', 'Multiple Choice'),
        ('fill_in_blank', 'Fill in the Blank'),
    ]
    
    quiz = models.ForeignKey(
        LessonQuiz,
        on_delete=models.CASCADE,
        related_name="questions",
        help_text="The quiz this question belongs to.",
    )
    question_text = models.TextField(
        help_text="The question text",
        verbose_name="Question",
    )
    question_type = models.CharField(
        max_length=20,
        choices=QUESTION_TYPES,
        default='multiple_choice',
        help_text="Type of question",
    )
    correct_answer = models.TextField(
        help_text="Correct answer(s). For multiple choice, use option letter (A, B, C, D). For fill in blank, use the exact answer or comma-separated acceptable answers.",
    )
    points = models.PositiveIntegerField(
        default=1,
        help_text="Points awarded for correct answer",
    )
    order = models.PositiveIntegerField(
        default=0,
        help_text="Order of question in quiz",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'created_at']
        verbose_name = "Lesson Quiz Question"
        verbose_name_plural = "Lesson Quiz Questions"

    def __str__(self):
        return f"{self.quiz.title} - Q{self.order + 1}"


class LessonQuizOption(models.Model):
    """Options for multiple choice questions in lesson quizzes"""
    question = models.ForeignKey(
        LessonQuizQuestion,
        on_delete=models.CASCADE,
        related_name="options",
        help_text="The question this option belongs to.",
    )
    option_text = models.CharField(
        max_length=500,
        help_text="The option text",
    )
    option_letter = models.CharField(
        max_length=1,
        help_text="Option letter (A, B, C, D, etc.)",
    )
    order = models.PositiveIntegerField(
        default=0,
        help_text="Order of option",
    )

    class Meta:
        ordering = ['order']
        verbose_name = "Lesson Quiz Option"
        verbose_name_plural = "Lesson Quiz Options"

    def __str__(self):
        return f"{self.question.quiz.title} - Q{self.question.order + 1} - {self.option_letter}"


class LessonQuizResponse(models.Model):
    """Student responses to lesson quizzes"""
    quiz = models.ForeignKey(
        LessonQuiz,
        on_delete=models.CASCADE,
        related_name="responses",
        help_text="The quiz this response is for.",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lesson_quiz_responses",
        limit_choices_to={"role": "student"},
        help_text="The student who submitted this response.",
    )
    question = models.ForeignKey(
        LessonQuizQuestion,
        on_delete=models.CASCADE,
        related_name="responses",
        help_text="The question this response is for.",
    )
    answer = models.TextField(
        help_text="Student's answer",
    )
    is_correct = models.BooleanField(
        default=False,
        help_text="Whether the answer is correct",
    )
    points_earned = models.PositiveIntegerField(
        default=0,
        help_text="Points earned for this answer",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']
        verbose_name = "Lesson Quiz Response"
        verbose_name_plural = "Lesson Quiz Responses"
        unique_together = ('quiz', 'student', 'question')

    def __str__(self):
        return f"{self.student.username} - {self.quiz.title} - Q{self.question.order + 1}"


class CourseNotification(models.Model):
    """Notifications for course updates, quizzes, or code challenges"""
    NOTIFICATION_TYPES = [
        ('quiz_added', 'Quiz Added'),
        ('quiz_edited', 'Quiz Edited'),
        ('code_challenge_added', 'Code Challenge Added'),
        ('code_challenge_edited', 'Code Challenge Updated'),
        ('code_challenge_completed', 'Code Challenge Completed'),
        ('course_updated', 'Course Updated'),
        ('lesson_added', 'Lesson Added'),
        ('material_added', 'Material Added'),
        ('assignment_added', 'Assignment Added'),
        ('assignment_edited', 'Assignment Edited'),
    ]
    
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="notifications",
        help_text="The course this notification is for.",
    )
    notification_type = models.CharField(
        max_length=32,
        choices=NOTIFICATION_TYPES,
        help_text="Type of notification",
    )
    title = models.CharField(
        max_length=255,
        help_text="Notification title",
    )
    message = models.TextField(
        help_text="Notification message",
    )
    is_read = models.BooleanField(
        default=False,
        help_text="Whether the notification has been read",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Link to related object (quiz, lesson, etc.)
    related_object_id = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="ID of related object (quiz, lesson, etc.)",
    )
    related_object_type = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text="Type of related object (quiz, lesson, etc.)",
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Course Notification"
        verbose_name_plural = "Course Notifications"

    def __str__(self):
        return f"{self.course.title} - {self.get_notification_type_display()}"


class CodeChallenge(models.Model):
    """Drag-and-drop code puzzles that belong to a course/lesson"""
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="code_challenges",
        help_text="The course this code challenge belongs to.",
    )
    lesson = models.ForeignKey(
        "Lesson",
        on_delete=models.CASCADE,
        related_name="code_challenges",
        null=True,
        blank=True,
        help_text="The lesson this challenge is attached to.",
    )
    title = models.CharField(
        max_length=255,
        help_text="A short title for this code challenge.",
    )
    instructions = models.TextField(
        blank=True,
        help_text="Instructions that students will see before attempting the challenge.",
    )
    max_attempts = models.PositiveIntegerField(
        default=3,
        help_text="Maximum number of attempts a student can make.",
    )
    points = models.PositiveIntegerField(
        default=100,
        help_text="Points awarded for a perfectly ordered challenge.",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Whether the challenge is currently available to students.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    timer_minutes = models.PositiveIntegerField(
        default=0,
        help_text="Optional time limit in minutes (0 for no limit).",
    )
    timer_required = models.BooleanField(
        default=False,
        help_text="Require a timer (timer_minutes must be greater than 0).",
    )

    class Meta:
        verbose_name = "Code Challenge"
        verbose_name_plural = "Code Challenges"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} - {self.course.title}"

    def attempts_for_student(self, student):
        return self.attempts.filter(student=student).order_by("attempt_number")

    def attempts_left(self, student):
        used = self.attempts_for_student(student).count()
        remaining = self.max_attempts - used
        return remaining if remaining >= 0 else 0


class CodePhrase(models.Model):
    """Individual phrases/snippets that build up a code challenge"""
    challenge = models.ForeignKey(
        CodeChallenge,
        on_delete=models.CASCADE,
        related_name="phrases",
        help_text="The code challenge this phrase belongs to.",
    )
    text = models.TextField(
        help_text="The code phrase or snippet students will drag into the right order.",
    )
    color = models.CharField(
        max_length=20,
        default="#FBBF24",
        help_text="Hex color or CSS color name displayed on the phrase card.",
    )
    order = models.PositiveIntegerField(
        default=0,
        help_text="The correct order ranking for this phrase.",
    )
    hint = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Optional hint for this phrase (visible to instructors only).",
    )
    or_group = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text="Optional group name for phrases that can appear in any order together."
    )

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"Phrase #{self.order + 1} for {self.challenge.title}"


class CodeChallengeAttempt(models.Model):
    """Tracks a student's attempt at a code challenge"""
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="code_challenge_attempts",
    )
    challenge = models.ForeignKey(
        CodeChallenge,
        on_delete=models.CASCADE,
        related_name="attempts",
    )
    attempt_number = models.PositiveIntegerField(
        help_text="1-based attempt number for ordering",
    )
    submitted_order = models.JSONField(
        default=list,
        help_text="List of phrase IDs in the order the student submitted.",
    )
    score = models.PositiveIntegerField(
        default=0,
        help_text="Points awarded for this attempt.",
    )
    is_correct = models.BooleanField(
        default=False,
        help_text="Whether the submitted order matches the correct order.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Code Challenge Attempt"
        verbose_name_plural = "Code Challenge Attempts"
        ordering = ["-created_at"]
        unique_together = ("student", "challenge", "attempt_number")

    def __str__(self):
        return f"{self.student.username} - {self.challenge.title} (Attempt {self.attempt_number})"


class TokenizedCodeChallenge(models.Model):
    """Code challenges that replace words with draggable blanks (type 2)."""
    lesson = models.ForeignKey(
        "Lesson",
        on_delete=models.CASCADE,
        related_name="tokenized_code_challenges",
        help_text="The lesson this challenge belongs to.",
    )
    title = models.CharField(
        max_length=255,
        default="Code Challenge",
        help_text="Title shown to instructors when editing or previewing the challenge.",
    )
    code = models.TextField(
        help_text="Raw snippet that students will interact with.",
    )
    points = models.PositiveIntegerField(
        default=1,
        help_text="Points awarded when the student completes the challenge correctly.",
    )
    max_attempts = models.PositiveIntegerField(
        default=3,
        help_text="Maximum number of attempts a student can take.",
    )
    blanks = models.JSONField(
        default=list,
        blank=True,
        help_text="Metadata for each blank (word_index, text, start, length, assigned).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Tokenized Code Challenge"
        verbose_name_plural = "Tokenized Code Challenges"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.lesson.title} - {self.title}"

    @property
    def word_bank(self):
        return [blank.get("text", "").strip() for blank in self.blanks if blank.get("text")]


class TokenizedCodeChallengeAttempt(models.Model):
    """Tracks a student's attempt at a tokenized (type 2) code challenge."""
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tokenized_code_challenge_attempts",
    )
    challenge = models.ForeignKey(
        TokenizedCodeChallenge,
        on_delete=models.CASCADE,
        related_name="type2_attempts",
    )
    attempt_number = models.PositiveIntegerField(help_text="1-based attempt number for ordering")
    assigned_blanks = models.JSONField(
        default=list,
        help_text="List of blank assignments submitted by the student.",
    )
    score = models.PositiveIntegerField(
        default=0,
        help_text="Points awarded for this attempt.",
    )
    is_correct = models.BooleanField(
        default=False,
        help_text="Whether every blank was filled with the expected value.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Tokenized Code Challenge Attempt"
        verbose_name_plural = "Tokenized Code Challenge Attempts"
        ordering = ["-created_at"]
        unique_together = ("student", "challenge", "attempt_number")

    def __str__(self):
        return f"{self.student.username} - {self.challenge.title} (Attempt {self.attempt_number})"
