from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.utils.text import slugify
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from courses.models import (
    Course, CourseReview, Enrollment, Lesson, LessonProgress, Wishlist, CourseBadge, StudentBadge, CourseMessage,
    PlatformQuiz, QuizQuestion, QuizOption, QuizResponse, CourseNotification,
    LessonQuiz, LessonQuizQuestion, LessonQuizOption, LessonQuizResponse
)
from users.models import CustomUser
from django.db.models import Q

from .models import AssignmentSubmission
from .serializers import AssignmentSubmissionSerializer


@api_view(["GET"])
def get_courses(request):
    courses = Course.objects.filter(status="Active")
    data = []

    for course in courses:
        instructor: CustomUser = course.instructor
        lessons: list[Lesson] = course.lessons.all()

        learning_points = [
            learning_point.strip()
            for learning_point in course.learning_points.split(";")
            if len(learning_point) > 1
        ]

        course_data = {
            "id": course.id,
            "title": course.title,
            "category": course.category.name if course.category else "Uncategorized",
            "description": course.description,
            "instructor": {
                "id": instructor.id,
                "name": instructor.get_full_name() or instructor.username,
                "image": instructor.userprofile.avatar_url,
            },
            "image": course.thumbnail_url,
            "duration": course.get_duration_display() if course.duration else "N/A",
            "level": course.get_level_display(),
            "students": f"{course.enrollment_set.count()}",
            "language": course.language,
            "rating": (
                f"{course.rating} ({course.review_count})"
                if hasattr(course, "rating")
                else "No ratings"
            ),
            "learningPoints": learning_points,
            "lessons": [
                {
                    "title": lesson.title,
                    "duration": lesson.get_duration_display(),
                }
                for lesson in lessons
            ],
        }

        data.append(course_data)

    return Response(data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def enroll_in_course(request, course_id):
    user = request.user
    
    # Prevent parents from enrolling
    if user.role == 'parent':
        return Response({"error": "Parents cannot enroll in courses. Please use a student account."}, status=403)
    
    # Only students can enroll
    if not user.is_student():
        return Response({"error": "Only students can enroll in courses."}, status=403)
    
    course = get_object_or_404(Course, id=course_id)

    enrollment, created = Enrollment.objects.get_or_create(student=user, course=course)

    if not created:
        # Already enrolled, get the last accessed lesson
        progress = LessonProgress.objects.filter(
            student=user, lesson__course=course
        ).latest("id")
        if progress:
            return redirect(
                f"/{slugify(course.title,allow_unicode=True)}/lesson/{progress.lesson.id}/"
            )

    # New enrollment or no previous progress, redirect to first lesson
    first_lesson = Lesson.objects.filter(course=course).earliest("created_at")
    if first_lesson:
        return redirect(
            f"/{slugify(course.title,allow_unicode=True)}/lesson/{first_lesson.id}/"
        )
    else:
        return Response({"detail": "No lessons found in this course."}, status=404)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_lesson_as_complete(request, lesson_id):
    user = request.user

    try:
        from courses.models import LessonQuiz, LessonQuizResponse
        lesson_progress = LessonProgress.objects.get(lesson__id=lesson_id, student=user)
        lesson = lesson_progress.lesson
        
        # Check if we're toggling (uncompleting) or completing
        toggle = request.data.get('toggle', False)
        if toggle and lesson_progress.completed:
            # Uncomplete the lesson
            lesson_progress.completed = False
            lesson_progress.save()
            
            # Update enrollment progress
            enrollment = Enrollment.objects.filter(
                student=user, 
                course=lesson_progress.lesson.course
            ).first()
            if enrollment:
                enrollment.calculate_progress()
                enrollment.completed = False  # Course can't be completed if a lesson is uncompleted
                enrollment.save()
            
            return Response({"completed": False, "message": "Lesson marked as incomplete"}, status=200)
        
        # If already completed and not toggling, just return success
        if lesson_progress.completed:
            return Response({"completed": True, "message": "Lesson is already completed"}, status=200)
        
        # Check if lesson has an active quiz
        lesson_quizzes = LessonQuiz.objects.filter(lesson=lesson, is_active=True)
        if lesson_quizzes.exists():
            # Check if all quizzes are completed
            for quiz in lesson_quizzes:
                total_questions = quiz.questions.count()
                if total_questions == 0:
                    continue  # Skip quizzes with no questions
                
                answered_questions = LessonQuizResponse.objects.filter(
                    quiz=quiz,
                    student=user
                ).values('question').distinct().count()
                
                if answered_questions < total_questions:
                    return Response({
                        "error": "Please complete the quiz before marking this lesson as complete.",
                        "quiz_incomplete": True
                    }, status=400)
        
        # Check if lesson has code challenges (type 1 - drag and drop)
        from courses.models import CodeChallenge, CodeChallengeAttempt
        code_challenges = CodeChallenge.objects.filter(lesson=lesson, is_active=True)
        if code_challenges.exists():
            for challenge in code_challenges:
                # Check if student has completed this challenge
                # A challenge is considered complete if:
                # 1. Student has at least one correct attempt, OR
                # 2. All attempts are exhausted (even if none were correct)
                attempts = CodeChallengeAttempt.objects.filter(
                    challenge=challenge,
                    student=user
                )
                has_correct_attempt = attempts.filter(is_correct=True).exists()
                attempts_count = attempts.count()
                attempts_exhausted = attempts_count >= challenge.max_attempts
                
                # Challenge is complete if solved OR all attempts exhausted
                is_complete = has_correct_attempt or attempts_exhausted
                
                if not is_complete:
                    return Response({
                        "error": "Please complete all code challenges before marking this lesson as complete.",
                        "code_challenge_incomplete": True
                    }, status=400)
        
        # Check if lesson has tokenized code challenges (type 2 - fill in blanks)
        from courses.models import TokenizedCodeChallenge, TokenizedCodeChallengeAttempt
        tokenized_challenges = TokenizedCodeChallenge.objects.filter(lesson=lesson)
        if tokenized_challenges.exists():
            for challenge in tokenized_challenges:
                # Check if student has completed this challenge
                # A challenge is considered complete if:
                # 1. Student has at least one correct attempt, OR
                # 2. All attempts are exhausted (even if none were correct)
                attempts = TokenizedCodeChallengeAttempt.objects.filter(
                    challenge=challenge,
                    student=user
                )
                has_correct_attempt = attempts.filter(is_correct=True).exists()
                attempts_count = attempts.count()
                attempts_exhausted = attempts_count >= challenge.max_attempts
                
                # Challenge is complete if solved OR all attempts exhausted
                is_complete = has_correct_attempt or attempts_exhausted
                
                if not is_complete:
                    return Response({
                        "error": "Please complete all code challenges before marking this lesson as complete.",
                        "code_challenge_incomplete": True
                    }, status=400)
        
        lesson_progress.completed = True
        lesson_progress.save()
        
        # Update enrollment progress
        enrollment = Enrollment.objects.filter(
            student=user, 
            course=lesson_progress.lesson.course
        ).first()
        course_completed = False
        if enrollment:
            enrollment.calculate_progress()
            # Mark course as completed if progress is 100%
            if enrollment.progress >= 100.0:
                # Check if this is the first time completing (wasn't completed before)
                was_already_completed = enrollment.completed
                enrollment.completed = True
                enrollment.save()
                course_completed = not was_already_completed  # Only true if just now completed
                
                # Award badge if course has one and student hasn't earned it yet
                try:
                    badge = CourseBadge.objects.get(course=enrollment.course)
                    StudentBadge.objects.get_or_create(
                        student=user,
                        badge=badge
                    )
                except CourseBadge.DoesNotExist:
                    pass  # No badge for this course
        
        response_data = {}
        if course_completed:
            response_data['course_completed'] = True
            response_data['course_id'] = lesson_progress.lesson.course.id
            response_data['course_title'] = lesson_progress.lesson.course.title
        
        return Response(response_data, status=200)
    except LessonProgress.DoesNotExist:
        pass

    return Response({"detail": "No lessons found in this course."}, status=404)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_assignment(request):
    serializer = AssignmentSubmissionSerializer(data=request.data)
    if serializer.is_valid():
        assignment = serializer.validated_data["assignment"]
        student = request.user

        # Prevent duplicate submission
        if AssignmentSubmission.objects.filter(
            assignment=assignment, student=student
        ).exists():
            return Response(
                {"message": "You have already submitted this assignment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        AssignmentSubmission.objects.create(
            assignment=assignment,
            student=student,
            attachment=serializer.validated_data.get("attachment"),
        )
        return Response(
            {
                "message": "Assignment submitted successfully. You will be notified once it's reviewed."
            },
            status=status.HTTP_201_CREATED,
        )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def add_review(request):
    # Check if user is a student
    if request.user.role != 'student':
        return Response({"error": "Only students can add reviews."}, status=403)
    data = request.data
    course = Course.objects.filter(id=data.get("course_id")).first()
    rating = data.get("rating", 0)
    
    if not course:
        return Response({"error": "Course not found"}, status=404)
    
    if not rating or rating < 1 or rating > 5:
        return Response({"error": "Please select a valid rating (1-5 stars)"}, status=400)
    
    # Check if student is enrolled and has completed all lessons
    from .models import Enrollment, LessonProgress
    enrollment = Enrollment.objects.filter(student=request.user, course=course).first()
    if not enrollment:
        return Response({"error": "You must be enrolled in this course to add a review."}, status=403)
    
    if not enrollment.completed:
        total_lessons = course.lessons.count()
        completed_lessons = LessonProgress.objects.filter(
            student=request.user,
            lesson__course=course,
            completed=True
        ).count()
        return Response({
            "error": f"You must complete all lessons before adding a review. You have completed {completed_lessons} of {total_lessons} lessons.",
            "completed_lessons": completed_lessons,
            "total_lessons": total_lessons
        }, status=403)

    try:
        review = CourseReview.objects.get(course=course, user=request.user)
        review.rating = rating
        review.comment = data.get("comment", "")
        review.save()
    except CourseReview.DoesNotExist:
        CourseReview.objects.create(
            course=course,
            user=request.user,
            rating=rating,
            comment=data.get("comment", ""),
        )
    return Response({"success": True, "message": "Review submitted successfully"}, status=201)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_review(request, review_id):
    try:
        review = CourseReview.objects.get(id=review_id, user=request.user)
        course_id = review.course.id
        review.delete()
        return Response({"success": True, "message": "Review deleted successfully", "course_id": course_id}, status=200)
    except CourseReview.DoesNotExist:
        return Response({"error": "Review not found or you don't have permission to delete it"}, status=404)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def toggle_wishlist(request, course_id):
    """Add or remove course from wishlist"""
    if not request.user.is_student():
        return Response({"error": "Only students can use wishlist."}, status=403)
    
    course = get_object_or_404(Course, id=course_id)
    wishlist_item, created = Wishlist.objects.get_or_create(
        student=request.user,
        course=course
    )
    
    if not created:
        # Remove from wishlist
        wishlist_item.delete()
        return Response({"message": "Removed from wishlist", "in_wishlist": False}, status=200)
    else:
        # Added to wishlist
        return Response({"message": "Added to wishlist", "in_wishlist": True}, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def preview_course(request, course_id):
    """Preview first lesson of a course without enrollment"""
    course = get_object_or_404(Course, id=course_id)
    first_lesson = course.get_first_lesson()
    
    if not first_lesson:
        return Response({"error": "No lessons available for preview."}, status=404)
    
    return redirect(
        f"/{slugify(course.title, allow_unicode=True)}/lesson/{first_lesson.id}/?preview=true"
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def chat_contacts(request):
    """Get list of contacts for chat (students/instructors from courses, or children for parents)"""
    user = request.user
    search_query = request.GET.get('search', '').strip()
    contacts = []
    
    # For parents: get linked children
    if user.role == 'parent':
        from users.models import StudentParentLink
        links = StudentParentLink.objects.filter(parent=user).select_related('student', 'student__userprofile')
        
        for link in links:
            child = link.student
            
            # Apply search filter if provided
            if search_query and (search_query.lower() not in child.username.lower() and search_query.lower() not in (child.email or '').lower()):
                continue
            
            # Get last message (parent-child messages don't require a course)
            last_message_obj = CourseMessage.objects.filter(
                sender__in=[user, child],
                recipient__in=[user, child],
                course__isnull=True  # Parent-child messages don't have a course
            ).order_by('-created_at').first()
            
            unread_count = CourseMessage.objects.filter(
                sender=child,
                recipient=user,
                course__isnull=True,
                is_read=False
            ).count()
            
            contacts.append({
                'id': child.id,
                'name': child.username,
                'email': child.email,
                'role': child.role,
                'avatar_url': child.userprofile.avatar_url if hasattr(child, 'userprofile') else '/images/default-avatar.jpg',
                'course_id': '',  # No course for parent-child chat
                'course_name': '',
                'last_message': last_message_obj.message[:50] + '...' if last_message_obj and last_message_obj.message else None,
                'has_unread': unread_count > 0,
                'unread_count': unread_count,
                'last_message_time': last_message_obj.created_at.isoformat() if last_message_obj else None,
            })
    
    # Get all courses where user is enrolled or is instructor
    elif user.role == 'instructor' or user.role == 'admin':
        # For instructors: get all students from their courses
        courses = Course.objects.filter(instructor=user)
        student_ids = set()
        for course in courses:
            enrollments = Enrollment.objects.filter(course=course)
            
            # Apply search filter if provided
            if search_query:
                enrollments = enrollments.filter(
                    Q(student__username__icontains=search_query) | Q(student__email__icontains=search_query)
                )
            
            for enrollment in enrollments:
                if enrollment.student.id not in student_ids:
                    student_ids.add(enrollment.student.id)
                    # Get last message from all courses between user and student
                    last_message_obj = CourseMessage.objects.filter(
                        sender__in=[user, enrollment.student],
                        recipient__in=[user, enrollment.student]
                    ).order_by('-created_at').first()
                    
                    # Count unread messages from this student across all courses
                    unread_count = CourseMessage.objects.filter(
                        sender=enrollment.student,
                        recipient=user,
                        is_read=False
                    ).count()
                    
                    # Get the most recent course where they have messages, or use current course
                    if last_message_obj:
                        recent_course = last_message_obj.course
                    else:
                        recent_course = course
                    
                    contacts.append({
                        'id': enrollment.student.id,
                        'name': enrollment.student.username,
                        'email': enrollment.student.email,
                        'role': enrollment.student.role,
                        'avatar_url': enrollment.student.userprofile.avatar_url,
                        'course_id': recent_course.id,
                        'course_name': recent_course.title,
                        'last_message': last_message_obj.message[:50] + '...' if last_message_obj and last_message_obj.message else None,
                        'has_unread': unread_count > 0,
                        'unread_count': unread_count,
                        'last_message_time': last_message_obj.created_at.isoformat() if last_message_obj else None,
                    })
    elif user.role == 'student':
        # For students: get linked parents first
        from users.models import StudentParentLink
        parent_links = StudentParentLink.objects.filter(student=user).select_related('parent', 'parent__userprofile')
        
        for link in parent_links:
            parent = link.parent
            
            # Apply search filter if provided
            if search_query and (search_query.lower() not in parent.username.lower() and search_query.lower() not in (parent.email or '').lower()):
                continue
            
            # Get last message (parent-child messages don't require a course)
            last_message_obj = CourseMessage.objects.filter(
                sender__in=[user, parent],
                recipient__in=[user, parent],
                course__isnull=True  # Parent-child messages don't have a course
            ).order_by('-created_at').first()
            
            unread_count = CourseMessage.objects.filter(
                sender=parent,
                recipient=user,
                course__isnull=True,
                is_read=False
            ).count()
            
            contacts.append({
                'id': parent.id,
                'name': parent.username,
                'email': parent.email,
                'role': parent.role,
                'avatar_url': parent.userprofile.avatar_url if hasattr(parent, 'userprofile') else '/images/default-avatar.jpg',
                'course_id': '',  # No course for parent-child chat
                'course_name': '',
                'last_message': last_message_obj.message[:50] + '...' if last_message_obj and last_message_obj.message else None,
                'has_unread': unread_count > 0,
                'unread_count': unread_count,
                'last_message_time': last_message_obj.created_at.isoformat() if last_message_obj else None,
            })
        
        # For students: get instructors from enrolled courses
        enrollments = Enrollment.objects.filter(student=user)
        instructor_ids = set()
        for enrollment in enrollments:
            instructor = enrollment.course.instructor
            
            # Apply search filter if provided
            if search_query and (search_query.lower() not in instructor.username.lower() and search_query.lower() not in instructor.email.lower()):
                continue
            
            if instructor.id not in instructor_ids:
                instructor_ids.add(instructor.id)
                # Get last message
                last_message_obj = CourseMessage.objects.filter(
                    course=enrollment.course,
                    sender__in=[user, instructor],
                    recipient__in=[user, instructor]
                ).order_by('-created_at').first()
                
                unread_count = CourseMessage.objects.filter(
                    course=enrollment.course,
                    sender=instructor,
                    recipient=user,
                    is_read=False
                ).count()
                
                contacts.append({
                    'id': instructor.id,
                    'name': instructor.username,
                    'email': instructor.email,
                    'role': instructor.role,
                    'avatar_url': instructor.userprofile.avatar_url,
                    'course_id': enrollment.course.id,
                    'course_name': enrollment.course.title,
                    'last_message': last_message_obj.message[:50] + '...' if last_message_obj and last_message_obj.message else None,
                    'has_unread': unread_count > 0,
                    'unread_count': unread_count,
                    'last_message_time': last_message_obj.created_at.isoformat() if last_message_obj else None,
                })
    
    # Sort by last message time (most recent first), then by name if no messages
    contacts.sort(key=lambda x: (x['last_message_time'] or '', x['name']), reverse=True)
    
    # Count total unread
    total_unread = sum(contact['unread_count'] for contact in contacts)
    
    return Response({
        'contacts': contacts,
        'unread_count': total_unread
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def chat_messages(request):
    """Get messages between current user and recipient"""
    user = request.user
    recipient_id = request.GET.get('recipient_id')
    course_id = request.GET.get('course_id')
    
    if not recipient_id:
        return Response({"error": "recipient_id is required"}, status=400)
    
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        recipient = User.objects.get(id=recipient_id)
    except User.DoesNotExist:
        return Response({"error": "Recipient not found"}, status=404)
    
    # Get messages
    messages_query = CourseMessage.objects.filter(
        sender__in=[user, recipient],
        recipient__in=[user, recipient]
    )
    
    if course_id:
        messages_query = messages_query.filter(course_id=course_id)
    elif course_id == '':
        # Empty string means no course (for parent-child messaging)
        messages_query = messages_query.filter(course__isnull=True)
    else:
        # If no course_id, get messages from all courses
        pass
    
    messages = messages_query.order_by('created_at')
    
    # Mark messages as read
    mark_read_query = CourseMessage.objects.filter(
        sender=recipient,
        recipient=user,
        is_read=False
    )
    if course_id == '':
        mark_read_query = mark_read_query.filter(course__isnull=True)
    elif course_id:
        mark_read_query = mark_read_query.filter(course_id=course_id)
    mark_read_query.update(is_read=True)
    
    messages_data = []
    for message in messages:
        messages_data.append({
            'id': message.id,
            'message': message.message,
            'is_sent': message.sender == user,
            'attachment': message.attachment.url if message.attachment else None,
            'attachment_url': message.attachment.url if message.attachment else None,
            'attachment_name': message.attachment.name.split('/')[-1] if message.attachment else None,
            'link': message.link,
            'time': message.created_at.strftime('%I:%M %p'),
            'date': message.created_at.strftime('%B %d, %Y'),
        })
    
    return Response({
        'messages': messages_data
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def chat_send(request):
    """Send a chat message"""
    user = request.user
    recipient_id = request.POST.get('recipient_id')
    course_id = request.POST.get('course_id')
    message_text = request.POST.get('message', '').strip()
    attachment_file = request.FILES.get('attachment')
    link = request.POST.get('link', '').strip()
    
    if not recipient_id:
        return Response({"error": "recipient_id is required"}, status=400)
    
    if not message_text and not attachment_file:
        return Response({"error": "Either message text or attachment is required"}, status=400)
    
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        recipient = User.objects.get(id=recipient_id)
    except User.DoesNotExist:
        return Response({"error": "Recipient not found"}, status=404)
    
    # Get or create course context
    course = None
    
    # Check if this is a parent-child relationship first
    from users.models import StudentParentLink
    is_parent_child = False
    if user.role == 'parent':
        is_parent_child = StudentParentLink.objects.filter(parent=user, student=recipient).exists()
    elif user.role == 'student':
        is_parent_child = StudentParentLink.objects.filter(parent=recipient, student=user).exists()
    
    # Handle course_id - empty string or None means parent-child messaging (no course)
    if course_id == '' or (not course_id and is_parent_child):
        # Parent-child messaging doesn't require a course
        course = None
    elif course_id:
        # course_id is provided and not empty - get the course
        try:
            course = Course.objects.get(id=course_id)
            # Verify user has access to this course
            if user.role == 'student':
                if not Enrollment.objects.filter(course=course, student=user).exists():
                    return Response({"error": "You are not enrolled in this course"}, status=403)
            elif user.role == 'instructor':
                if course.instructor != user:
                    return Response({"error": "You are not the instructor of this course"}, status=403)
        except Course.DoesNotExist:
            return Response({"error": "Course not found"}, status=404)
    else:
        # No course_id provided - try to find a common course (if not parent-child)
        if not is_parent_child:
            if user.role == 'instructor':
                courses = Course.objects.filter(instructor=user)
                for course_obj in courses:
                    if Enrollment.objects.filter(course=course_obj, student=recipient).exists():
                        course = course_obj
                        break
            elif user.role == 'student':
                enrollments = Enrollment.objects.filter(student=user)
                for enrollment in enrollments:
                    if enrollment.course.instructor == recipient:
                        course = enrollment.course
                        break
    
    # Only require course for non-parent-child messaging
    if not course and not is_parent_child:
        return Response({"error": "No common course found. Please specify a course."}, status=400)
    
    # Create message
    message = CourseMessage.objects.create(
        course=course,
        sender=user,
        recipient=recipient,
        subject=f"Message from {user.username}",
        message=message_text,
        attachment=attachment_file if attachment_file else None,
        link=link if link else None,
    )
    
    return Response({
        'success': True,
        'message_id': message.id
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def chat_unread_count(request):
    """Get count of unread messages"""
    user = request.user
    unread_count = CourseMessage.objects.filter(
        recipient=user,
        is_read=False
    ).count()
    
    return Response({
        'unread_count': unread_count
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def add_quiz_question(request):
    """Add a question to a platform quiz"""
    user = request.user
    quiz_id = request.data.get('quiz_id')
    question_text = request.data.get('question_text', '').strip()
    question_type = request.data.get('question_type', 'multiple_choice')
    correct_answer = request.data.get('correct_answer', '').strip()
    points = request.data.get('points', 1)
    options = request.data.get('options', [])  # For multiple choice: [{'text': '...', 'letter': 'A'}, ...]
    
    if not quiz_id or not question_text or not correct_answer:
        return Response({'error': 'Quiz ID, question text, and correct answer are required'}, status=400)
    
    try:
        quiz = PlatformQuiz.objects.get(id=quiz_id, course__instructor=user)
    except PlatformQuiz.DoesNotExist:
        return Response({'error': 'Quiz not found or you do not have permission'}, status=404)
    
    # Get next order number
    from django.db.models import Max
    max_order = QuizQuestion.objects.filter(quiz=quiz).aggregate(Max('order'))['order__max'] or -1
    
    question = QuizQuestion.objects.create(
        quiz=quiz,
        question_text=question_text,
        question_type=question_type,
        correct_answer=correct_answer,
        points=int(points),
        order=max_order + 1
    )
    
    # Add options for multiple choice questions
    if question_type == 'multiple_choice' and options:
        for opt in options:
            QuizOption.objects.create(
                question=question,
                option_text=opt.get('text', ''),
                option_letter=opt.get('letter', ''),
                order=opt.get('order', 0)
            )
    
    return Response({
        'success': True,
        'question_id': question.id,
        'message': 'Question added successfully'
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_quiz_questions(request, quiz_id):
    """Get all questions for a platform quiz"""
    try:
        quiz = PlatformQuiz.objects.get(id=quiz_id)
        # Check permission
        if request.user.role == 'student':
            # Check if student is enrolled
            if not Enrollment.objects.filter(course=quiz.course, student=request.user).exists():
                return Response({'error': 'You are not enrolled in this course'}, status=403)
        elif request.user.role == 'instructor':
            if quiz.course.instructor != request.user:
                return Response({'error': 'You do not have permission'}, status=403)
        
        questions = QuizQuestion.objects.filter(quiz=quiz).prefetch_related('options').order_by('order')
        data = []
        for q in questions:
            question_data = {
                'id': q.id,
                'question_text': q.question_text,
                'question_type': q.question_type,
                'points': q.points,
                'order': q.order,
                'options': []
            }
            if q.question_type == 'multiple_choice':
                for opt in q.options.all():
                    question_data['options'].append({
                        'id': opt.id,
                        'text': opt.option_text,
                        'letter': opt.option_letter,
                        'order': opt.order
                    })
            # Don't send correct_answer to students
            if request.user.role != 'student' or request.user == quiz.course.instructor:
                question_data['correct_answer'] = q.correct_answer
            
            data.append(question_data)
        
        return Response({
            'success': True,
            'questions': data
        })
    except PlatformQuiz.DoesNotExist:
        return Response({'error': 'Quiz not found'}, status=404)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_quiz_answer(request):
    """Submit an answer to a quiz question"""
    user = request.user
    if user.role != 'student':
        return Response({'error': 'Only students can submit quiz answers'}, status=403)
    
    quiz_id = request.data.get('quiz_id')
    question_id = request.data.get('question_id')
    answer = request.data.get('answer', '').strip()
    
    if not quiz_id or not question_id or not answer:
        return Response({'error': 'Quiz ID, question ID, and answer are required'}, status=400)
    
    try:
        quiz = PlatformQuiz.objects.get(id=quiz_id, is_active=True)
        question = QuizQuestion.objects.get(id=question_id, quiz=quiz)
        
        # Check if student is enrolled
        if not Enrollment.objects.filter(course=quiz.course, student=user).exists():
            return Response({'error': 'You are not enrolled in this course'}, status=403)
        
        # Check if already answered
        existing_response = QuizResponse.objects.filter(
            quiz=quiz,
            student=user,
            question=question
        ).first()
        
        if existing_response:
            return Response({'error': 'You have already answered this question'}, status=400)
        
        # Check if answer is correct
        is_correct = False
        points_earned = 0
        
        if question.question_type == 'multiple_choice':
            is_correct = answer.upper() == question.correct_answer.upper()
        elif question.question_type == 'fill_in_blank':
            # For fill in blank, check against comma-separated acceptable answers
            correct_answers = [a.strip().lower() for a in question.correct_answer.split(',')]
            is_correct = answer.strip().lower() in correct_answers
        
        if is_correct:
            points_earned = question.points
        
        # Create response
        response = QuizResponse.objects.create(
            quiz=quiz,
            student=user,
            question=question,
            answer=answer,
            is_correct=is_correct,
            points_earned=points_earned
        )
        
        return Response({
            'success': True,
            'is_correct': is_correct,
            'points_earned': points_earned,
            'response_id': response.id
        })
    except (PlatformQuiz.DoesNotExist, QuizQuestion.DoesNotExist):
        return Response({'error': 'Quiz or question not found'}, status=404)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_lesson_quiz_answer(request):
    """Submit an answer to a lesson quiz question"""
    user = request.user
    # Allow both students and instructors (for testing) to submit quiz answers
    # if user.role != 'student':
    #     return Response({'error': 'Only students can submit quiz answers'}, status=403)
    
    quiz_id = request.data.get('quiz_id')
    question_id = request.data.get('question_id')
    answer = request.data.get('answer', '').strip()
    
    if not quiz_id or not question_id or not answer:
        return Response({'error': 'Quiz ID, question ID, and answer are required'}, status=400)
    
    try:
        quiz = LessonQuiz.objects.get(id=quiz_id, is_active=True)
        question = LessonQuizQuestion.objects.get(id=question_id, quiz=quiz)
        
        # Check if student is enrolled in the course or if user is the instructor
        is_enrolled = Enrollment.objects.filter(course=quiz.lesson.course, student=user).exists()
        is_instructor = quiz.lesson.course.instructor == user
        if not is_enrolled and not is_instructor:
            return Response({'error': 'You are not enrolled in this course'}, status=403)
        
        # Check if already answered
        existing_response = LessonQuizResponse.objects.filter(
            quiz=quiz,
            student=user,
            question=question
        ).first()
        
        if existing_response:
            return Response({'error': 'You have already answered this question'}, status=400)
        
        # Check if answer is correct
        is_correct = False
        points_earned = 0
        
        if question.question_type == 'multiple_choice':
            is_correct = answer.upper() == question.correct_answer.upper()
        elif question.question_type == 'fill_in_blank':
            # For fill in blank, check against comma-separated acceptable answers
            correct_answers = [a.strip().lower() for a in question.correct_answer.split(',')]
            is_correct = answer.strip().lower() in correct_answers
        
        if is_correct:
            points_earned = question.points
        
        # Create response
        response = LessonQuizResponse.objects.create(
            quiz=quiz,
            student=user,
            question=question,
            answer=answer,
            is_correct=is_correct,
            points_earned=points_earned
        )
        
        return Response({
            'success': True,
            'is_correct': is_correct,
            'points_earned': points_earned,
            'response_id': response.id
        })
    except (LessonQuiz.DoesNotExist, LessonQuizQuestion.DoesNotExist):
        return Response({'error': 'Quiz or question not found'}, status=404)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_lesson_quiz_questions(request, quiz_id):
    """Get all questions for a lesson quiz"""
    try:
        quiz = LessonQuiz.objects.get(id=quiz_id, is_active=True)
        
        # Check if student is enrolled
        if request.user.role == 'student':
            if not Enrollment.objects.filter(course=quiz.lesson.course, student=request.user).exists():
                return Response({'error': 'You are not enrolled in this course'}, status=403)
        
        questions = LessonQuizQuestion.objects.filter(quiz=quiz).order_by('order')
        questions_data = []
        
        for question in questions:
            question_data = {
                'id': question.id,
                'question_text': question.question_text,
                'question_type': question.question_type,
                'points': question.points,
                'order': question.order,
                'options': []
            }
            
            # Add options for multiple choice questions
            if question.question_type == 'multiple_choice':
                options = LessonQuizOption.objects.filter(question=question).order_by('order')
                for option in options:
                    question_data['options'].append({
                        'id': option.id,
                        'option_text': option.option_text,
                        'option_letter': option.option_letter,
                        'order': option.order
                    })
            
            questions_data.append(question_data)
        
        return Response({
            'quiz_id': quiz.id,
            'quiz_title': quiz.title,
            'quiz_description': quiz.description,
            'time_limit_minutes': quiz.time_limit_minutes,
            'questions': questions_data
        })
    except LessonQuiz.DoesNotExist:
        return Response({'error': 'Quiz not found'}, status=404)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_notifications(request):
    """Get notifications for the current user"""
    user = request.user
    
    if user.role == 'student':
        # Get notifications for courses the student is enrolled in
        enrollments = Enrollment.objects.filter(student=user)
        course_ids = [e.course.id for e in enrollments]
        notifications = CourseNotification.objects.filter(
            course_id__in=course_ids
        ).order_by('-created_at')[:50]
    else:
        # Instructors/admins see notifications for their courses
        courses = Course.objects.filter(instructor=user)
        notifications = CourseNotification.objects.filter(
            course__in=courses
        ).order_by('-created_at')[:50]
    
    data = []
    for notif in notifications:
        data.append({
            'id': notif.id,
            'type': notif.notification_type,
            'title': notif.title,
            'message': notif.message,
            'is_read': notif.is_read,
            'created_at': notif.created_at.isoformat(),
            'course_title': notif.course.title,
            'related_object_id': notif.related_object_id,
            'related_object_type': notif.related_object_type,
        })
    
    unread_count = sum(1 for n in notifications if not n.is_read)
    
    return Response({
        'success': True,
        'notifications': data,
        'unread_count': unread_count
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_notification_read(request, notification_id):
    """Mark a notification as read"""
    try:
        notification = CourseNotification.objects.get(id=notification_id)
        notification.is_read = True
        notification.save()
        return Response({'success': True})
    except CourseNotification.DoesNotExist:
        return Response({'error': 'Notification not found'}, status=404)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def chat_search_students(request):
    """Search for students (for instructors only)"""
    user = request.user
    search_query = request.GET.get('q', '').strip()
    
    if user.role != 'instructor' and user.role != 'admin':
        return Response({"error": "Only instructors can search for students"}, status=403)
    
    if not search_query or len(search_query) < 2:
        return Response({
            'students': [],
            'message': 'Please enter at least 2 characters to search'
        })
    
    # Get all students enrolled in instructor's courses
    courses = Course.objects.filter(instructor=user)
    enrolled_student_ids = set()
    for course in courses:
        enrolled_student_ids.update(
            Enrollment.objects.filter(course=course).values_list('student_id', flat=True)
        )
    
    # Search for students by username or email
    from django.contrib.auth import get_user_model
    User = get_user_model()
    students = User.objects.filter(
        role='student'
    ).filter(
        Q(username__icontains=search_query) | Q(email__icontains=search_query)
    ).exclude(id=user.id)[:20]  # Limit to 20 results
    
    students_data = []
    for student in students:
        # Check if student is enrolled in any of instructor's courses
        is_enrolled = student.id in enrolled_student_ids
        
        # Get the most recent course where they're enrolled
        course = None
        if is_enrolled:
            enrollment = Enrollment.objects.filter(
                course__instructor=user,
                student=student
            ).select_related('course').order_by('-course__created_at').first()
            if enrollment:
                course = enrollment.course
        
        # If student is enrolled but no course found (shouldn't happen), skip
        if is_enrolled and not course:
            continue
        
        # Check if there are any existing messages (across all courses)
        has_messages = False
        if is_enrolled:
            has_messages = CourseMessage.objects.filter(
                sender__in=[user, student],
                recipient__in=[user, student]
            ).exists()
        
        students_data.append({
            'id': student.id,
            'name': student.username,
            'email': student.email,
            'avatar_url': student.userprofile.avatar_url,
            'is_enrolled': is_enrolled,
            'course_id': course.id if course else None,
            'course_name': course.title if course else None,
            'has_messages': has_messages,
        })
    
    # Sort: enrolled students with messages first, then enrolled without messages, then not enrolled
    students_data.sort(key=lambda x: (
        not x['is_enrolled'],  # Not enrolled last
        not x['has_messages'] if x['is_enrolled'] else True,  # Enrolled without messages after enrolled with messages
        x['name'].lower()  # Alphabetically
    ))
    
    return Response({
        'students': students_data,
        'query': search_query
    })
