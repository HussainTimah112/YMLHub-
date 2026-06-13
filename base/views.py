from django.contrib.auth.decorators import login_required
from collections import defaultdict
from django.contrib import messages
from django.db.models import Q
from django.http import HttpRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify

from courses.models import (
    Assignment,
    AssignmentSubmission,
    CodeChallenge,
    CodeChallengeAttempt,
    Course,
    CourseCategory,
    CourseNotification,
    CourseReview,
    Enrollment,
    Lesson,
    LessonProgress,
    LessonQuiz,
    LessonQuizQuestion,
    LessonQuizOption,
    LessonQuizResponse,
    TokenizedCodeChallenge,
    TokenizedCodeChallengeAttempt,
    Wishlist,
)
from django.db.models import Avg, Count, Max, Sum
from quizzes.models import QuizAttempt
from users.models import StudentParentLink
from django.http import JsonResponse, HttpResponse
from django.template.loader import render_to_string
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from io import BytesIO
from datetime import datetime
from .models import SupportTicket, SupportTicketAttachment
from .forms import SupportTicketForm
from .report_utils import generate_progress_report_pdf
from django.core.paginator import Paginator


def landing_page(request: HttpRequest):
    return render(request, "base/landing-page.html")


@login_required
def dashboard_view(request: HttpRequest):
    return render(request, "base/dashboard.html")


@login_required
def profile_view(request: HttpRequest):
    user = request.user

    context = {
        "user": user,
    }
    return render(request, "base/profile.html", context)


@login_required
def lesson_view(request: HttpRequest, course_title, lesson_id):
    # Prevent parents from accessing course content
    if request.user.role == 'parent':
        messages.error(request, "Parents cannot access course content. Please use a student account to view lessons.")
        return redirect("courses")
    
    from courses.models import CourseMaterial, CourseVideo
    lesson = get_object_or_404(Lesson, id=lesson_id)
    
    # Allow students and instructors (especially course instructors) to access lessons
    is_instructor = request.user.is_instructor()
    is_student = request.user.is_student()
    
    if not (is_student or is_instructor):
        messages.error(request, "Only students and instructors can access course lessons.")
        return redirect("courses")
    
    # Only create lesson_progress for students
    lesson_progress = None
    enrollment = None
    if is_student:
        lesson_progress, created = LessonProgress.objects.get_or_create(
            lesson=lesson, student=request.user
        )
        # Update last accessed time
        lesson_progress.save()  # This will update last_accessed due to auto_now=True
        
        # Update enrollment progress
        enrollment = Enrollment.objects.filter(student=request.user, course=lesson.course).first()
        if enrollment:
            enrollment.calculate_progress()

    # Get next lesson (greater id in the same course)
    next_lesson = (
        Lesson.objects.filter(course=lesson.course, id__gt=lesson.id)
        .order_by("id")
        .first()
    )

    # Get previous lesson (smaller id in the same course)
    previous_lesson = (
        Lesson.objects.filter(course=lesson.course, id__lt=lesson.id)
        .order_by("-id")
        .first()
    )

    course_lessons = list()
    for course_lesson in Lesson.objects.filter(course=lesson.course):
        is_completed = False
        # Only check completion status for students
        if is_student:
            course_lesson_progress = LessonProgress.objects.filter(
                lesson__id=course_lesson.id, student=request.user
            )
            if course_lesson_progress.exists():
                is_completed = course_lesson_progress[0].completed

        course_lessons.append(
            {
                "id": course_lesson.id,
                "title": course_lesson.title,
                "is_completed": is_completed,
            }
        )

    # Only get assignment submissions and quiz data for students
    assignment_submission = None
    attempts_dict = {}
    lesson_quizzes = LessonQuiz.objects.none()
    lesson_quiz_responses = {}
    quiz_completion_status = {}
    
    if is_student:
        try:
            assignment_submission = AssignmentSubmission.objects.filter(
                assignment=lesson.assignment, student=request.user
            )
            if assignment_submission.exists():
                assignment_submission = assignment_submission.first()
        except:
            assignment_submission = None
        
        # Get old quizzes (from quizzes app)
        quizzes = lesson.quizzes.all()

        # Get all quiz attempts by this user for this lesson (old quizzes)
        attempts = QuizAttempt.objects.filter(
            student=request.user, quiz__in=quizzes
        ).select_related("quiz")

        # Map attempts by quiz id for easier lookup in template
        attempts_dict = {attempt.quiz.id: attempt for attempt in attempts}
        
        # Get lesson quizzes (new multiple choice quizzes) - show if student is enrolled
        lesson_quizzes = LessonQuiz.objects.filter(
            lesson=lesson, is_active=True
        ).prefetch_related('questions__options') if enrollment else LessonQuiz.objects.none()
        
        # Get student responses for lesson quizzes
        if lesson_quizzes.exists():
            responses = LessonQuizResponse.objects.filter(
                student=request.user,
                quiz__in=lesson_quizzes
            ).select_related('question')
            for response in responses:
                if response.quiz_id not in lesson_quiz_responses:
                    lesson_quiz_responses[response.quiz_id] = {}
                lesson_quiz_responses[response.quiz_id][response.question_id] = {
                    'answer': response.answer,
                    'is_correct': response.is_correct,
                    'points_earned': response.points_earned
                }
            
            # Check quiz completion status
            for quiz in lesson_quizzes:
                total_questions = quiz.questions.count()
                if total_questions == 0:
                    quiz_completion_status[quiz.id] = {'is_completed': True, 'total': 0, 'answered': 0}
                    continue
                
                answered_questions = responses.filter(quiz=quiz).values('question').distinct().count()
                quiz_completion_status[quiz.id] = {
                    'is_completed': answered_questions >= total_questions,
                    'total': total_questions,
                    'answered': answered_questions
                }
    
    # Get course materials and videos
    materials = CourseMaterial.objects.filter(course=lesson.course)
    videos = CourseVideo.objects.filter(course=lesson.course)
    # Get active code challenges for this lesson
    lesson_code_challenges = []
    lesson_tokenized_challenges = []
    code_challenges_qs = CodeChallenge.objects.filter(lesson=lesson, is_active=True).prefetch_related('phrases')
    tokenized_challenges_qs = TokenizedCodeChallenge.objects.filter(lesson=lesson).order_by('-created_at')

    code_attempts_by_challenge = defaultdict(list)
    tokenized_attempts_by_challenge = defaultdict(list)

    if request.user.is_student():
        code_attempts = CodeChallengeAttempt.objects.filter(student=request.user, challenge__in=code_challenges_qs).order_by('attempt_number')
        for attempt in code_attempts:
            code_attempts_by_challenge[attempt.challenge_id].append(attempt)
        type2_attempts = TokenizedCodeChallengeAttempt.objects.filter(student=request.user, challenge__in=tokenized_challenges_qs).order_by('attempt_number')
        for attempt in type2_attempts:
            tokenized_attempts_by_challenge[attempt.challenge_id].append(attempt)

    for challenge in code_challenges_qs:
        history = code_attempts_by_challenge.get(challenge.id, [])
        attempts_used = len(history)
        is_completed = any(attempt.is_correct for attempt in history)
        attempts_remaining = max(0, challenge.max_attempts - attempts_used)
        attempts_exhausted = attempts_remaining == 0 and not is_completed
        lesson_code_challenges.append({
            "challenge": challenge,
            "attempts_used": attempts_used,
            "attempts_remaining": attempts_remaining,
            "is_completed": is_completed,
            "attempts_exhausted": attempts_exhausted,
            "last_attempt": history[-1] if history else None,
        })

    for challenge in tokenized_challenges_qs:
        history = tokenized_attempts_by_challenge.get(challenge.id, [])
        attempts_used = len(history)
        is_completed = any(attempt.is_correct for attempt in history)
        attempts_remaining = max(0, challenge.max_attempts - attempts_used)
        attempts_exhausted = attempts_remaining == 0 and not is_completed
        lesson_tokenized_challenges.append({
            "challenge": challenge,
            "attempts_used": attempts_used,
            "attempts_remaining": attempts_remaining,
            "is_completed": is_completed,
            "attempts_exhausted": attempts_exhausted,
            "last_attempt": history[-1] if history else None,
        })

    context = {
        "lesson": lesson,
        "course_lessons": course_lessons,
        "lesson_progress": lesson_progress,
        "assignment_submission": assignment_submission,
        "attempts": attempts_dict,
        "lesson_quizzes": lesson_quizzes,
        "lesson_quiz_responses": lesson_quiz_responses,
        "course_title": course_title,
        "next_lesson": next_lesson,
        "previous_lesson": previous_lesson,
        "materials": materials,
        "videos": videos,
        "enrollment": enrollment,
        "is_instructor": is_instructor,
        "is_student": is_student,
        "lesson_code_challenges": lesson_code_challenges,
        "lesson_tokenized_challenges": lesson_tokenized_challenges,
    }
    return render(request, "base/lesson.html", context)


@login_required
def courses_view(request: HttpRequest):
    courses = Course.objects.filter(status="Active")
    q = request.GET.get("q")
    category = request.GET.get("category")
    rating = request.GET.get("rating")
    difficulty = request.GET.get("difficulty")
    
    # Get wishlist for current user
    wishlist_course_ids = []
    if request.user.is_authenticated and request.user.is_student():
        wishlist_course_ids = list(Wishlist.objects.filter(student=request.user).values_list('course_id', flat=True))
    
    # Get enrollment progress for enrolled courses
    enrollment_progress = {}
    if request.user.is_authenticated:
        # For parents, also check their children's enrollments
        if request.user.role == 'parent':
            # Get linked children
            from users.models import StudentParentLink
            children = StudentParentLink.objects.filter(parent=request.user).values_list('student', flat=True)
            enrollments = Enrollment.objects.filter(student__in=children).select_related('course', 'student')
            for enrollment in enrollments:
                enrollment.calculate_progress()
                enrollment_progress[enrollment.course.id] = enrollment.progress
        else:
            enrollments = Enrollment.objects.filter(student=request.user).select_related('course')
            for enrollment in enrollments:
                enrollment.calculate_progress()
                enrollment_progress[enrollment.course.id] = enrollment.progress

    if q:
        courses = courses.filter(Q(title__icontains=q) | Q(description__icontains=q))

    # Filter by category (optional)
    if category and category != "all":
        courses = courses.filter(category__name__iexact=category)

    # Filter by rating
    if rating and rating != "all":
        min_rating = int(rating[0])  # Converts "4+" to 4
        courses = [course for course in courses if course.rating >= min_rating]

    # Filter by difficulty
    if difficulty and difficulty != "all":
        courses = courses.filter(level=difficulty)

    context = {
        "courses": courses,
        "categories": CourseCategory.objects.all(),
        "wishlist_course_ids": wishlist_course_ids,
        "enrollment_progress": enrollment_progress,
    }
    return render(request, "base/courses.html", context)


@login_required
def course_view(request: HttpRequest, course_slug, course_id):
    from courses.models import (
        CourseMaterial, CourseVideo, LessonProgress, CourseQuiz, CourseBadge, StudentBadge,
        PlatformQuiz, QuizQuestion, QuizResponse
    )
    course = get_object_or_404(Course.objects.prefetch_related('lessons__lesson_quizzes', 'lessons__assignment'), id=course_id)
    course_reviews = CourseReview.objects.filter(course=course).select_related('user', 'user__userprofile').order_by('-created_at')
    enrollment = Enrollment.objects.filter(student=request.user, course=course).first()
    materials = CourseMaterial.objects.filter(course=course)
    videos = CourseVideo.objects.filter(course=course)
    
    # Get course quizzes (only active ones for students, all for instructors)
    if request.user == course.instructor or request.user.role == 'admin' or request.user.is_staff or request.user.is_superuser:
        quizzes = CourseQuiz.objects.filter(course=course)
        platform_quizzes = PlatformQuiz.objects.filter(course=course).prefetch_related('questions__options')
    else:
        quizzes = CourseQuiz.objects.filter(course=course, is_active=True)
        platform_quizzes = PlatformQuiz.objects.filter(course=course, is_active=True).prefetch_related('questions__options')
    
    # Get student responses for platform quizzes (to show which questions they've answered)
    student_responses = {}
    if enrollment and request.user.is_authenticated:
        responses = QuizResponse.objects.filter(
            student=request.user,
            quiz__course=course
        ).select_related('question')
        for response in responses:
            if response.quiz_id not in student_responses:
                student_responses[response.quiz_id] = {}
            student_responses[response.quiz_id][response.question_id] = {
                'answer': response.answer,
                'is_correct': response.is_correct,
                'points_earned': response.points_earned
            }
    
    # Calculate progress if enrolled
    if enrollment:
        enrollment.calculate_progress()
    
    # Get lesson completion status for enrolled students
    lesson_completion_status = {}
    if enrollment:
        completed_lessons = LessonProgress.objects.filter(
            student=request.user,
            lesson__course=course,
            completed=True
        ).values_list('lesson_id', flat=True)
        lesson_completion_status = {lesson_id: True for lesson_id in completed_lessons}
    
    # Check if student has earned badge for this course
    has_badge = False
    student_badge = None
    if enrollment and enrollment.completed:
        try:
            badge = CourseBadge.objects.get(course=course)
            student_badge = StudentBadge.objects.filter(student=request.user, badge=badge).first()
            has_badge = student_badge is not None
        except CourseBadge.DoesNotExist:
            pass
    
    # Check if course is in wishlist
    in_wishlist = False
    if request.user.is_authenticated and request.user.is_student():
        in_wishlist = Wishlist.objects.filter(student=request.user, course=course).exists()
    
    # Get rating breakdown
    rating_breakdown = course.get_rating_breakdown()

    context = {
        "course": course,
        "enrollment": enrollment,
        "course_reviews": course_reviews,
        "materials": materials,
        "videos": videos,
        "quizzes": quizzes,
        "platform_quizzes": platform_quizzes,
        "student_responses": student_responses,
        "in_wishlist": in_wishlist,
        "rating_breakdown": rating_breakdown,
        "lesson_completion_status": lesson_completion_status,
        "has_badge": has_badge,
        "student_badge": student_badge,
    }
    return render(request, "base/course.html", context)


DURATION_TO_HOURS = {
    "5_min": 5 / 60,
    "10_min": 10 / 60,
    "15_min": 15 / 60,
    "30_min": 30 / 60,
    "45_min": 45 / 60,
    "1_hour": 1,
    "1.5_hours": 1.5,
    "2_hours": 2,
}


def get_total_badges_earned(completed_lessons_count):
    badges = [
        1,
        5,
        10,
        25,
        50,
    ]

    earned = [threshold for threshold in badges if completed_lessons_count >= threshold]
    return len(earned)


@login_required
def student_dashboard(request: HttpRequest):
    enrolled_courses = Enrollment.objects.filter(student=request.user)
    
    # Calculate progress for each enrolled course
    for enrollment in enrolled_courses:
        enrollment.calculate_progress()
    
    progress = LessonProgress.objects.filter(
        student=request.user, completed=True
    ).select_related("lesson")
    # Duration field was removed from Lesson model, so we calculate based on a default
    # You can modify this to use course duration or another metric if needed
    hours_spent = 0  # Default to 0 since lesson duration field no longer exists

    completed_lessons = progress.count()

    total_badges_earned = get_total_badges_earned(completed_lessons)
    
    # Get last viewed lesson for "Continue Learning"
    last_viewed_progress = LessonProgress.objects.filter(
        student=request.user
    ).select_related("lesson", "lesson__course").order_by("-last_accessed").first()
    
    context = {
        "enrolled_courses": enrolled_courses,
        "completed_lessons": completed_lessons,
        "hours_spent": round(hours_spent, 2),
        "total_badges_earned": total_badges_earned,
        "last_viewed_lesson": last_viewed_progress.lesson if last_viewed_progress else None,
        "last_viewed_course": last_viewed_progress.lesson.course if last_viewed_progress else None,
    }
    return render(request, "base/student-dashboard.html", context)


@login_required
def parent_link_child(request: HttpRequest):
    """Separate page for parents to link with child accounts"""
    if request.user.role != "parent":
        return redirect("landing")
    
    from users.models import ParentLinkRequest, StudentParentLink
    
    # Get pending link requests sent by this parent (waiting for admin approval)
    pending_requests = ParentLinkRequest.objects.filter(
        parent=request.user,
        status=ParentLinkRequest.Status.PENDING
    ).select_related('student', 'student__userprofile').order_by('-requested_at')
    
    # Get rejected requests to show feedback
    rejected_requests = ParentLinkRequest.objects.filter(
        parent=request.user,
        status=ParentLinkRequest.Status.REJECTED
    ).select_related('student', 'student__userprofile', 'reviewed_by').order_by('-requested_at')[:5]
    
    # Get already linked children
    links = StudentParentLink.objects.filter(parent=request.user).select_related(
        "student", "student__userprofile"
    )
    linked_children = [link.student for link in links]
    
    context = {
        "pending_requests": list(pending_requests),
        "rejected_requests": list(rejected_requests),
        "linked_children": linked_children,
    }
    return render(request, "base/parent-link-child.html", context)


@login_required
def parent_dashboard(request: HttpRequest):
    if request.user.role != "parent":
        return redirect("landing")
    
    from courses.models import (
        Enrollment, LessonProgress, Assignment, AssignmentSubmission, 
        CourseMessage, StudentBadge, Lesson
    )
    from users.models import StudentParentLink
    
    # Get all children
    links = StudentParentLink.objects.filter(parent=request.user).select_related(
        "student", "student__userprofile"
    )
    children = [link.student for link in links]
    
    # Prepare detailed data for each child
    children_data = []
    for child in children:
        # Get enrollments with progress
        enrollments = Enrollment.objects.filter(student=child).select_related(
            'course', 'course__instructor'
        )
        
        # Calculate progress for each enrollment
        for enrollment in enrollments:
            enrollment.calculate_progress()
        
        # Get recent lesson completions
        recent_completions = LessonProgress.objects.filter(
            student=child, completed=True
        ).select_related('lesson', 'lesson__course').order_by('-completed_at')[:5]
        
        # Get assignments and submissions
        assignments = Assignment.objects.filter(
            lesson__course__enrollment__student=child
        ).select_related('lesson', 'lesson__course').distinct()
        
        assignment_data = []
        for assignment in assignments:
            submission = AssignmentSubmission.objects.filter(
                student=child, assignment=assignment
            ).order_by('-submitted_at').first()
            assignment_data.append({
                'assignment': assignment,
                'submission': submission,
                'course': assignment.lesson.course,
            })
        
        # Get recent messages from instructors
        recent_messages = CourseMessage.objects.filter(
            recipient=child
        ).select_related('sender', 'course').order_by('-created_at')[:5]
        
        # Get badges earned
        badges_earned = StudentBadge.objects.filter(
            student=child
        ).select_related('badge', 'badge__course').order_by('-earned_at')[:5]
        
        # Calculate statistics
        total_lessons_completed = LessonProgress.objects.filter(
            student=child, completed=True
        ).count()
        
        total_courses = enrollments.count()
        completed_courses = enrollments.filter(completed=True).count()
        in_progress_courses = enrollments.filter(completed=False).count()
        
        children_data.append({
            'student': child,
            'enrollments': enrollments,
            'recent_completions': recent_completions,
            'assignments': assignment_data,
            'recent_messages': recent_messages,
            'badges_earned': badges_earned,
            'stats': {
                'total_lessons_completed': total_lessons_completed,
                'total_courses': total_courses,
                'completed_courses': completed_courses,
                'in_progress_courses': in_progress_courses,
            }
        })
    
    context = {
        "children_progress": children,
        "children_data": children_data,
    }
    return render(request, "base/parent-dashboard.html", context)


@login_required
def parent_progress_dashboard(request: HttpRequest):
    if request.user.role != "parent":
        return redirect("landing")

    links = StudentParentLink.objects.filter(parent=request.user).select_related("student")
    children = [link.student for link in links]
    children_data = []
    for child in children:
        enrollments = Enrollment.objects.filter(student=child).select_related("course")
        for enrollment in enrollments:
            enrollment.calculate_progress()

        assignment_submissions = AssignmentSubmission.objects.filter(
            student=child
        ).select_related("assignment__lesson__course").order_by("-submitted_at")
        assignment_avg = assignment_submissions.aggregate(avg=Avg("score"))["avg"] or 0
        latest_assignment = assignment_submissions.first()

        lesson_quiz_attempts = LessonQuizResponse.objects.filter(student=child)
        platform_quiz_attempts = QuizResponse.objects.filter(student=child)
        quiz_attempt_count = (
            lesson_quiz_attempts.values("quiz_id").distinct().count()
            + platform_quiz_attempts.values("quiz_id").distinct().count()
        )
        quiz_points = (
            lesson_quiz_attempts.aggregate(total=Sum("points_earned"))["total"] or 0
        ) + (platform_quiz_attempts.aggregate(total=Sum("points_earned"))["total"] or 0)
        latest_quiz_attempt = lesson_quiz_attempts.order_by("-submitted_at").first() or platform_quiz_attempts.order_by("-submitted_at").first()

        code_attempts = CodeChallengeAttempt.objects.filter(student=child)
        code_total = code_attempts.count()
        code_solved = code_attempts.filter(is_correct=True).count()
        code_best = code_attempts.aggregate(best=Max("score"))["best"] or 0
        latest_code = code_attempts.order_by("-created_at").first()

        children_data.append({
            "student": child,
            "enrollments": enrollments,
            "assignments": {
                "count": assignment_submissions.count(),
                "average": round(assignment_avg, 1) if assignment_avg else 0,
                "latest": latest_assignment,
            },
            "quizzes": {
                "attempts": quiz_attempt_count,
                "points": round(quiz_points, 1),
                "latest": latest_quiz_attempt,
            },
            "code": {
                "attempts": code_total,
                "solved": code_solved,
                "best_score": code_best,
                "latest": latest_code,
            },
        })

    context = {
        "children_data": children_data,
    }
    return render(request, "base/parent-progress.html", context)


@login_required
def instructor_profile(request: HttpRequest, instructor_id):
    """Display instructor profile with their courses and ratings"""
    from users.models import CustomUser
    instructor = get_object_or_404(CustomUser, id=instructor_id, role="instructor")
    instructor_courses = Course.objects.filter(instructor=instructor, status="Active")
    
    # Calculate instructor stats
    total_students = Enrollment.objects.filter(course__instructor=instructor).values('student').distinct().count()
    total_courses = instructor_courses.count()
    avg_rating = instructor_courses.aggregate(avg=Avg('reviews__rating'))['avg'] or 0
    
    context = {
        "instructor": instructor,
        "courses": instructor_courses,
        "total_students": total_students,
        "total_courses": total_courses,
        "avg_rating": round(avg_rating, 1),
    }
    return render(request, "base/instructor-profile.html", context)


@login_required
def compare_courses(request: HttpRequest):
    """Compare multiple courses side-by-side"""
    course_ids = request.GET.getlist('courses')
    courses = Course.objects.filter(id__in=course_ids, status="Active")[:4]  # Max 4 courses
    
    context = {
        "courses": courses,
    }
    return render(request, "base/compare-courses.html", context)


@login_required
def wishlist_view(request: HttpRequest):
    """View all wishlisted courses"""
    if not request.user.is_student():
        return redirect("courses")
    
    wishlist_items = Wishlist.objects.filter(student=request.user).select_related('course')
    courses = [item.course for item in wishlist_items]
    
    context = {
        "courses": courses,
        "wishlist_items": wishlist_items,
    }
    return render(request, "base/wishlist.html", context)


@login_required
def student_assignments(request: HttpRequest):
    """View all assignments for enrolled courses"""
    if not request.user.is_student():
        return redirect("dashboard")
    
    from django.utils import timezone
    
    # Get all enrolled courses
    enrollments = Enrollment.objects.filter(student=request.user).select_related('course')
    course_ids = [e.course.id for e in enrollments]
    
    # Get all assignments for enrolled courses
    assignments = Assignment.objects.filter(
        lesson__course__id__in=course_ids
    ).select_related('lesson', 'lesson__course', 'quiz').order_by('-due_date')
    
    # Get assignment submissions
    submissions = AssignmentSubmission.objects.filter(
        student=request.user,
        assignment__in=assignments
    ).select_related('assignment')
    submission_dict = {sub.assignment.id: sub for sub in submissions}
    
    # Get unread assignment notifications count
    unread_count = CourseNotification.objects.filter(
        course__id__in=course_ids,
        notification_type='assignment_added',
        is_read=False
    ).count()
    
    # Categorize assignments
    upcoming = []
    past_due = []
    completed = []
    
    now = timezone.now()
    for assignment in assignments:
        submission = submission_dict.get(assignment.id)
        if submission:
            completed.append({
                'assignment': assignment,
                'submission': submission,
                'status': 'completed'
            })
        elif assignment.due_date < now:
            past_due.append({
                'assignment': assignment,
                'submission': None,
                'status': 'past_due'
            })
        else:
            upcoming.append({
                'assignment': assignment,
                'submission': None,
                'status': 'upcoming'
            })
    
    # Get active tab
    active_tab = request.GET.get('tab', 'upcoming')
    
    context = {
        'upcoming': upcoming,
        'past_due': past_due,
        'completed': completed,
        'active_tab': active_tab,
        'unread_count': unread_count,
    }
    return render(request, "base/student-assignments.html", context)


@login_required
def my_courses(request: HttpRequest):
    """View all enrolled courses for the student"""
    if not request.user.is_student():
        return redirect("dashboard")
    
    # Get all enrolled courses
    enrollments = Enrollment.objects.filter(student=request.user).select_related('course', 'course__instructor')
    
    # Calculate progress for each enrolled course
    for enrollment in enrollments:
        enrollment.calculate_progress()
    
    # Sort by enrollment date (most recent first)
    enrollments = enrollments.order_by('-enrolled_at')

    active_tab = request.GET.get('tab', 'courses')
    code_challenges_by_course = []

    tokenized_challenges_by_course = []
    if active_tab == 'code_challenges' and enrollments.exists():
        course_ids = [enrollment.course.id for enrollment in enrollments]
        challenges = CodeChallenge.objects.filter(course_id__in=course_ids).prefetch_related('phrases')
        attempts = CodeChallengeAttempt.objects.filter(student=request.user, challenge__in=challenges).order_by('attempt_number')

        attempts_by_challenge = defaultdict(list)
        for attempt in attempts:
            attempts_by_challenge[attempt.challenge_id].append(attempt)

        challenges_by_course = defaultdict(list)
        for challenge in challenges:
            challenges_by_course[challenge.course_id].append(challenge)

        type2_challenges = TokenizedCodeChallenge.objects.filter(lesson__course_id__in=course_ids).select_related('lesson__course', 'lesson__course__instructor').order_by('-created_at')
        type2_attempts = TokenizedCodeChallengeAttempt.objects.filter(student=request.user, challenge__in=type2_challenges).order_by('attempt_number')

        type2_attempts_by_challenge = defaultdict(list)
        for attempt in type2_attempts:
            type2_attempts_by_challenge[attempt.challenge_id].append(attempt)

        type2_by_course = defaultdict(list)
        for challenge in type2_challenges:
            type2_by_course[challenge.lesson.course_id].append(challenge)

        for enrollment in enrollments:
            course = enrollment.course
            course_items = []
            for challenge in challenges_by_course.get(course.id, []):
                challenge_attempts = attempts_by_challenge.get(challenge.id, [])
                attempts_used = len(challenge_attempts)
                course_items.append({
                    "challenge": challenge,
                    "attempts_used": attempts_used,
                    "attempts_remaining": max(0, challenge.max_attempts - attempts_used),
                    "is_completed": any(attempt.is_correct for attempt in challenge_attempts),
                    "last_attempt": challenge_attempts[-1] if challenge_attempts else None,
                })
            if course_items:
                code_challenges_by_course.append({
                    "course": course,
                    "challenges": course_items,
                })

            type2_items = []
            for challenge in type2_by_course.get(course.id, []):
                challenge_attempts = type2_attempts_by_challenge.get(challenge.id, [])
                attempts_used = len(challenge_attempts)
                type2_items.append({
                    "challenge": challenge,
                    "attempts_used": attempts_used,
                    "attempts_remaining": max(0, challenge.max_attempts - attempts_used),
                    "is_completed": any(attempt.is_correct for attempt in challenge_attempts),
                    "last_attempt": challenge_attempts[-1] if challenge_attempts else None,
                })
            if type2_items:
                tokenized_challenges_by_course.append({
                    "course": course,
                    "challenges": type2_items,
                })
    
    context = {
        'enrollments': enrollments,
        'active_tab': active_tab,
        'code_challenges_by_course': code_challenges_by_course,
        'tokenized_challenges_by_course': tokenized_challenges_by_course,
    }
    return render(request, "base/my-courses.html", context)


@login_required
def student_quizzes(request: HttpRequest):
    """View all quizzes for enrolled courses"""
    if not request.user.is_student():
        return redirect("dashboard")
    
    from django.utils import timezone
    from courses.models import LessonQuiz, LessonQuizResponse, LessonQuizQuestion
    
    # Get all enrolled courses
    enrollments = Enrollment.objects.filter(student=request.user).select_related('course')
    course_ids = [e.course.id for e in enrollments]
    
    # Get all quizzes for enrolled courses (only active quizzes)
    quizzes = LessonQuiz.objects.filter(
        lesson__course__id__in=course_ids,
        is_active=True
    ).select_related('lesson', 'lesson__course').order_by('-created_at')
    
    # Get quiz responses for this student
    quiz_responses = LessonQuizResponse.objects.filter(
        student=request.user,
        quiz__in=quizzes
    ).select_related('quiz', 'question')
    
    # Build a dictionary to track which quizzes are completed
    # A quiz is completed if student has answered all questions
    quiz_completion = {}
    for quiz in quizzes:
        total_questions = quiz.questions.count()
        answered_questions = quiz_responses.filter(quiz=quiz).values('question').distinct().count()
        quiz_completion[quiz.id] = {
            'total': total_questions,
            'answered': answered_questions,
            'is_completed': total_questions > 0 and answered_questions >= total_questions
        }
    
    # Get unread quiz notifications count
    unread_count = CourseNotification.objects.filter(
        course__id__in=course_ids,
        notification_type__in=['quiz_added', 'quiz_edited'],
        is_read=False
    ).count()
    
    # Categorize quizzes
    upcoming = []
    past_due = []
    completed = []
    
    now = timezone.now()
    for quiz in quizzes:
        completion_info = quiz_completion.get(quiz.id, {'is_completed': False})
        
        if completion_info['is_completed']:
            # Get the latest response time
            latest_response = quiz_responses.filter(quiz=quiz).order_by('-submitted_at').first()
            completed.append({
                'quiz': quiz,
                'completed_at': latest_response.submitted_at if latest_response else quiz.created_at,
                'completion_info': completion_info,
                'status': 'completed'
            })
        else:
            # For quizzes, we don't have due dates, so we'll categorize by creation date
            # Quizzes created more than 7 days ago without completion are "past due"
            days_since_creation = (now - quiz.created_at).days
            if days_since_creation > 7:
                past_due.append({
                    'quiz': quiz,
                    'completion_info': completion_info,
                    'status': 'past_due'
                })
            else:
                upcoming.append({
                    'quiz': quiz,
                    'completion_info': completion_info,
                    'status': 'upcoming'
                })
    
    # Get active tab
    active_tab = request.GET.get('tab', 'upcoming')
    
    context = {
        'upcoming': upcoming,
        'past_due': past_due,
        'completed': completed,
        'active_tab': active_tab,
        'unread_count': unread_count,
    }
    return render(request, "base/student-quizzes.html", context)


@login_required
def student_notifications(request: HttpRequest):
    """View all notifications for enrolled courses"""
    if not request.user.is_student():
        return redirect("dashboard")
    
    from users.models import ParentLinkRequest
    
    # Get all enrolled courses
    enrollments = Enrollment.objects.filter(student=request.user).select_related('course')
    course_ids = [e.course.id for e in enrollments]
    
    # Get all notifications for enrolled courses
    notifications = CourseNotification.objects.filter(
        course__id__in=course_ids
    ).select_related('course').order_by('-created_at')
    
    # Parent link requests removed - students do not receive notifications
    # Admin approval only
    parent_link_requests_list = []
    
    if False:  # Disabled - students don't receive parent link requests
        status_breakdown = list(
            ParentLinkRequest.objects.filter(student=request.user)
            .values('status')
            .annotate(count=Count('id'))
        )
        logger.info(f"Status breakdown: {status_breakdown}")
    
    # Additional check: verify the student object
    logger.info(f"Student object type: {type(request.user)}, ID: {request.user.id}, Username: {request.user.username}")
    
    # Get unread count (only count actual notifications, not parent requests)
    unread_count = notifications.filter(is_read=False).count()
    
    # Ensure unread_count is a valid integer
    if unread_count is None:
        unread_count = 0
    
    # Mark notification as read if requested
    if request.GET.get('mark_read'):
        try:
            notif_id = int(request.GET.get('mark_read'))
            notification = CourseNotification.objects.get(id=notif_id, course__id__in=course_ids)
            notification.is_read = True
            notification.save()
            messages.success(request, "Notification marked as read.")
            # Properly construct the redirect URL with query parameters
            from django.urls import reverse
            tab = request.GET.get('tab', 'all')
            return redirect(reverse('student-notifications') + f'?tab={tab}')
        except (ValueError, CourseNotification.DoesNotExist):
            pass
    
    # Categorize notifications and get related lesson info
    all_notifications = []
    quiz_notifications = []
    assignment_notifications = []
    code_challenge_notifications = []
    other_notifications = []
    
    from courses.models import LessonQuiz, Assignment, Lesson
    
    for notification in notifications:
        notification_data = {
            'notification': notification,
            'course': notification.course,
            'lesson': None,
            'lesson_id': None,
        }
        
        # Get lesson information for assignments and quizzes
        if notification.related_object_type == 'assignment' and notification.related_object_id:
            try:
                assignment = Assignment.objects.select_related('lesson').get(id=notification.related_object_id)
                notification_data['lesson'] = assignment.lesson
                notification_data['lesson_id'] = assignment.lesson.id
            except Assignment.DoesNotExist:
                pass
        elif notification.related_object_type == 'lesson_quiz' and notification.related_object_id:
            try:
                quiz = LessonQuiz.objects.select_related('lesson').get(id=notification.related_object_id)
                notification_data['lesson'] = quiz.lesson
                notification_data['lesson_id'] = quiz.lesson.id
            except LessonQuiz.DoesNotExist:
                pass
        
        all_notifications.append(notification_data)
        
        if notification.notification_type in ['quiz_added', 'quiz_edited']:
            quiz_notifications.append(notification_data)
        elif notification.notification_type in ['assignment_added', 'assignment_edited']:
            assignment_notifications.append(notification_data)
        elif notification.notification_type in ['code_challenge_added', 'code_challenge_edited', 'code_challenge_completed']:
            code_challenge_notifications.append(notification_data)
        else:
            other_notifications.append(notification_data)
    
    # Get active tab
    active_tab = request.GET.get('tab', 'all')
    
    # parent_link_requests_list is already validated and filtered list from above
    parent_requests_count = len(parent_link_requests_list)
    
    # Final verification log
    logger.info(f"DEBUG Final context: parent_requests_count={parent_requests_count}, list_length={len(parent_link_requests_list)}")
    
    # Additional validation: Ensure student username matches current user
    if request.user.username:
        logger.info(f"Current student username: '{request.user.username}' - Verified in database")
    
    context = {
        'all_notifications': all_notifications,
        'quiz_notifications': quiz_notifications,
        'assignment_notifications': assignment_notifications,
        'code_challenge_notifications': code_challenge_notifications,
        'other_notifications': other_notifications,
        'parent_link_requests': parent_link_requests_list,
        'active_tab': active_tab,
        'unread_count': unread_count,
        'parent_requests_count': parent_requests_count,
    }
    return render(request, "base/student-notifications.html", context)


@login_required
def student_link_requests(request: HttpRequest):
    """Dedicated page for students to view connected parents."""
    if not request.user.is_student():
        return redirect("dashboard")
    
    linked_parents = StudentParentLink.objects.filter(
        student=request.user
    ).select_related('parent', 'parent__userprofile').order_by('-created_at')
    
    context = {
        "linked_parents": linked_parents,
    }
    return render(request, "base/student-link-requests.html", context)


@login_required
def student_progress_dashboard(request: HttpRequest):
    """Dashboard for admins and instructors to track student progress"""
    # Check if user is admin or instructor
    if not (request.user.is_admin() or request.user.is_instructor() or request.user.is_staff or request.user.is_superuser):
        messages.error(request, "You don't have permission to access this page.")
        return redirect("dashboard")
    
    from users.models import CustomUser
    from django.db.models import Count, Q
    
    # Get filter parameters
    course_id = request.GET.get('course_id')
    student_id = request.GET.get('student_id')
    search_query = request.GET.get('search', '')
    
    # Get courses - all courses for admin, only instructor's courses for instructors
    if request.user.is_admin() or request.user.is_staff or request.user.is_superuser:
        courses = Course.objects.all().order_by('-created_at')
    else:
        courses = Course.objects.filter(instructor=request.user).order_by('-created_at')
    
    # Get enrollments with progress
    enrollments_query = Enrollment.objects.select_related('student', 'course', 'course__instructor')
    
    # Filter by course if specified
    if course_id:
        enrollments_query = enrollments_query.filter(course_id=course_id)
    elif not request.user.is_admin() and not request.user.is_staff and not request.user.is_superuser:
        # For instructors, only show enrollments for their courses
        enrollments_query = enrollments_query.filter(course__instructor=request.user)
    
    # Filter by student if specified
    if student_id:
        enrollments_query = enrollments_query.filter(student_id=student_id)
    
    # Search by student name or username
    if search_query:
        enrollments_query = enrollments_query.filter(
            Q(student__username__icontains=search_query) |
            Q(student__first_name__icontains=search_query) |
            Q(student__last_name__icontains=search_query) |
            Q(student__email__icontains=search_query)
        )
    
    # Calculate progress for each enrollment
    enrollments = []
    for enrollment in enrollments_query:
        enrollment.calculate_progress()
        
        # Get lesson progress details
        lesson_progress = LessonProgress.objects.filter(
            student=enrollment.student,
            lesson__course=enrollment.course
        ).select_related('lesson')
        
        completed_lessons = lesson_progress.filter(completed=True).count()
        total_lessons = Lesson.objects.filter(course=enrollment.course).count()
        
        enrollments.append({
            'enrollment': enrollment,
            'completed_lessons': completed_lessons,
            'total_lessons': total_lessons,
            'lesson_progress': lesson_progress,
        })
    
    # Get all students for filter dropdown (only students enrolled in relevant courses)
    if request.user.is_admin() or request.user.is_staff or request.user.is_superuser:
        students = CustomUser.objects.filter(role='student').order_by('username')
    else:
        # For instructors, only show students enrolled in their courses
        student_ids = Enrollment.objects.filter(
            course__instructor=request.user
        ).values_list('student_id', flat=True).distinct()
        students = CustomUser.objects.filter(id__in=student_ids, role='student').order_by('username')
    
    # Statistics
    total_students = students.count()
    total_enrollments = len(enrollments)
    completed_courses = sum(1 for e in enrollments if e['enrollment'].completed)
    in_progress_courses = total_enrollments - completed_courses
    
    notifications = CourseNotification.objects.filter(
        course__instructor=request.user,
        notification_type='code_challenge_completed'
    ).select_related('course').order_by('-created_at')[:6]

    context = {
        'enrollments': enrollments,
        'courses': courses,
        'students': students,
        'selected_course_id': int(course_id) if course_id else None,
        'selected_student_id': int(student_id) if student_id else None,
        'search_query': search_query,
        'total_students': total_students,
        'total_enrollments': total_enrollments,
        'completed_courses': completed_courses,
        'in_progress_courses': in_progress_courses,
        'notifications': notifications,
    }
    
    return render(request, "base/student-progress-dashboard.html", context)


def export_progress_report(request: HttpRequest, student_id=None):
    """Export student progress report as PDF - can be used by students, admins, or instructors"""
    from users.models import CustomUser
    
    # Determine which student's report to generate
    if student_id:
        # Admin or instructor generating report for a specific student
        if not (request.user.is_admin() or request.user.is_instructor() or request.user.is_staff or request.user.is_superuser):
            messages.error(request, "You don't have permission to generate reports for other students.")
            return redirect("dashboard")
        
        target_student = get_object_or_404(CustomUser, id=student_id, role='student')
        
        # For instructors, verify the student is enrolled in at least one of their courses
        if request.user.is_instructor() and not (request.user.is_staff or request.user.is_superuser):
            if not Enrollment.objects.filter(
                student=target_student,
                course__instructor=request.user
            ).exists():
                messages.error(request, "You can only generate reports for students enrolled in your courses.")
                return redirect("student-progress-dashboard")
    else:
        # Student generating their own report
        if not request.user.is_student():
            messages.error(request, "Please specify a student ID or access this page as a student.")
            return redirect("dashboard")
        target_student = request.user
    
    generated_by = request.user if (student_id and request.user != target_student) else None
    filename, pdf_bytes = generate_progress_report_pdf(target_student, generated_by=generated_by)
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def set_language(request: HttpRequest):
    lang_code = request.GET.get("lang", "en")
    response = JsonResponse({"message": f"Language set to '{lang_code}'"})
    response.set_cookie(
        key="currentLang",
        value=lang_code,
        max_age=30 * 24 * 60 * 60  # 30 days in seconds
    )
    return response


@login_required
def support_ticket_create(request: HttpRequest):
    """Create a new support ticket"""
    if request.method == 'POST':
        form = SupportTicketForm(request.POST, request.FILES)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.user = request.user
            ticket.save()
            
            # Handle file attachments
            files = request.FILES.getlist('attachments')
            for file in files:
                if file.size > 10 * 1024 * 1024:  # 10MB limit
                    messages.warning(request, f"File {file.name} is too large. Maximum size is 10MB.")
                    continue
                
                SupportTicketAttachment.objects.create(
                    ticket=ticket,
                    file=file,
                    file_name=file.name,
                    file_size=file.size
                )
            
            messages.success(request, f"Support ticket #{ticket.ticket_number} has been created successfully!")
            return redirect('support_ticket_detail', ticket_id=ticket.id)
    else:
        form = SupportTicketForm()
    
    return render(request, "base/support_ticket_create.html", {
        "form": form
    })


@login_required
def support_ticket_list(request: HttpRequest):
    """List all support tickets for the current user"""
    all_tickets = SupportTicket.objects.filter(user=request.user)
    
    # Calculate statistics before filtering
    stats = {
        'total': all_tickets.count(),
        'open': all_tickets.filter(status='open').count(),
        'in_progress': all_tickets.filter(status='in_progress').count(),
        'resolved': all_tickets.filter(status='resolved').count(),
        'closed': all_tickets.filter(status='closed').count(),
    }
    
    # Filter by status if provided
    status_filter = request.GET.get('status', '')
    tickets = all_tickets
    if status_filter:
        tickets = tickets.filter(status=status_filter)
    
    # Pagination
    paginator = Paginator(tickets, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, "base/support_ticket_list.html", {
        "tickets": page_obj,
        "status_filter": status_filter,
        "stats": stats,
    })


@login_required
def support_ticket_detail(request: HttpRequest, ticket_id: int):
    """View details of a specific support ticket"""
    ticket = get_object_or_404(SupportTicket, id=ticket_id, user=request.user)
    attachments = ticket.attachments.all()
    
    return render(request, "base/support_ticket_detail.html", {
        "ticket": ticket,
        "attachments": attachments,
    })
