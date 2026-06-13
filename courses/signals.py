from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db.models import Q

from .models import (
    PlatformQuiz,
    Course,
    Enrollment,
    CourseNotification,
    Assignment,
    CodeChallenge,
)


@receiver(post_save, sender=PlatformQuiz)
def create_quiz_notification(sender, instance, created, **kwargs):
    """Create notifications for enrolled students when a quiz is added"""
    if created and instance.is_active:
        # Get all enrolled students
        enrollments = Enrollment.objects.filter(course=instance.course)
        
        for enrollment in enrollments:
            CourseNotification.objects.create(
                course=instance.course,
                notification_type='quiz_added',
                title=f"New Quiz: {instance.title}",
                message=f"A new quiz '{instance.title}' has been added to {instance.course.title}. Time limit: {instance.time_limit_minutes} minutes.",
                related_object_id=instance.id,
                related_object_type='platform_quiz',
            )


def create_quiz_notification_manual(course, quiz, is_edit=False):
    """Manual function to create quiz notifications (called from views)"""
    enrollments = Enrollment.objects.filter(course=course)
    
    notification_type = 'quiz_edited' if is_edit else 'quiz_added'
    title_prefix = 'Quiz Updated' if is_edit else 'New Quiz'
    message_prefix = 'has been updated' if is_edit else 'has been added'
    
    for enrollment in enrollments:
        CourseNotification.objects.create(
            course=course,
            notification_type=notification_type,
            title=f"{title_prefix}: {quiz.title}",
            message=f"A quiz '{quiz.title}' {message_prefix} in {course.title}. Time limit: {quiz.time_limit_minutes} minutes.",
            related_object_id=quiz.id,
            related_object_type='lesson_quiz',
        )


def create_assignment_notification(course, assignment, is_edit=False):
    """Create notifications for enrolled students when an assignment is added or edited"""
    enrollments = Enrollment.objects.filter(course=course)
    
    notification_type = 'assignment_edited' if is_edit else 'assignment_added'
    title_prefix = 'Assignment Updated' if is_edit else 'New Assignment'
    message_prefix = 'has been updated' if is_edit else 'has been added'
    
    for enrollment in enrollments:
        CourseNotification.objects.create(
            course=course,
            notification_type=notification_type,
            title=f"{title_prefix}: {assignment.title}",
            message=f"An assignment '{assignment.title}' {message_prefix} in {course.title}. Due: {assignment.due_date.strftime('%B %d, %Y at %I:%M %p')}.",
            related_object_id=assignment.id,
            related_object_type='assignment',
        )


def create_code_challenge_notification(course, challenge, is_edit=False):
    """Notify students when a code challenge is added or updated"""
    enrollments = Enrollment.objects.filter(course=course)

    notification_type = 'code_challenge_edited' if is_edit else 'code_challenge_added'
    title_prefix = 'Code Challenge Updated' if is_edit else 'New Code Challenge'
    message_prefix = 'has been improved' if is_edit else 'is ready'

    for enrollment in enrollments:
        CourseNotification.objects.create(
            course=course,
            notification_type=notification_type,
            title=f"{title_prefix}: {challenge.title}",
            message=f"'{challenge.title}' {message_prefix} in {course.title}.",
            related_object_id=challenge.id,
            related_object_type='code_challenge',
        )


def create_code_challenge_completion_notification(challenge, student, score, attempt_id=None):
    """Notify a student (and instructor optionally) when the challenge is completed"""
    student_label = student.get_full_name() or student.username
    message = f"{student_label} completed '{challenge.title}' with {score} pts."
    CourseNotification.objects.create(
        course=challenge.course,
        notification_type='code_challenge_completed',
        title="A challenge has been solved",
        message=message,
        related_object_id=attempt_id or challenge.id,
        related_object_type='code_challenge_attempt' if attempt_id else 'code_challenge',
    )
