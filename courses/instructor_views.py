from datetime import datetime
from io import BytesIO
import json
import zipfile

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.db.models import Count, Max, Sum

from base.report_utils import generate_progress_report_pdf
from users.models import CustomUser, StudentParentLink

from users.decorators import instructor_required
from .models import (
    Assignment,
    AssignmentSubmission,
    CodeChallenge,
    CodePhrase,
    Course,
    CourseBadge,
    CourseMaterial,
    CourseMessage,
    CourseNotification,
    CourseQuiz,
    CourseVideo,
    Enrollment,
    Lesson,
    LessonProgress,
    LessonQuiz,
    LessonQuizOption,
    LessonQuizQuestion,
    LessonQuizResponse,
    PlatformQuiz,
    QuizOption,
    QuizQuestion,
    QuizResponse,
    TokenizedCodeChallenge,
)
from .forms import CourseForm

CHALLENGE_TAB_OVERVIEW_DISPLAY = "Challenges"
CHALLENGE_TAB_OVERVIEW_VALUE = CHALLENGE_TAB_OVERVIEW_DISPLAY.lower()
CODE_CHALLENGE_TAB_DISPLAY = "Phrases Challenge"
CODE_CHALLENGE_TAB_VALUE = CODE_CHALLENGE_TAB_DISPLAY.lower()
CHALLENGE_TYPE2_TAB_DISPLAY = "Words Challenge"
CHALLENGE_TYPE2_TAB_VALUE = CHALLENGE_TYPE2_TAB_DISPLAY.lower()

@instructor_required
def instructor_courses(request):
    qs = (Course.objects
          .filter(instructor=request.user)
          .annotate(student_count=Count("enrollment"))
          .prefetch_related('lessons', 'lessons__lesson_quizzes', 'lessons__assignment')
          .order_by("-created_at"))
    q = request.GET.get("q") or ""
    status = request.GET.get("status") or ""
    if q:
        qs = qs.filter(title__icontains=q)
    if status:
        qs = qs.filter(status=status)
    
    # Calculate total students across all courses
    total_students = sum(course.enrollment_set.count() for course in qs)
    published_count = qs.filter(status="Active").count()
    
    return render(request, "instructor/courses_list.html",
                  {
                      "courses": qs, 
                      "q": q, 
                      "status": status,
                      "total_students": total_students,
                      "published_count": published_count,
                  })

TABS = [
    'General',
    'Lessons',
    'Add Assignment',
    'Quizzes',
    CHALLENGE_TAB_OVERVIEW_DISPLAY,
]

@instructor_required
def course_create(request):
    if request.method == "POST":
        # Check if this is a lesson creation request (shouldn't happen on create page, but handle it)
        content_type = request.POST.get("content_type", "")
        if content_type == "lesson":
            messages.error(request, "Please save the course first before adding lessons.")
            form = CourseForm()
            return render(request, "instructor/course_builder.html", {
                "form": form, 
                "course": None, 
                "materials": [],
                "videos": [],
                "lessons": [],
                "active_tab": request.POST.get("tab", "general"), 
                "tabs": TABS,
                "challenge_tab_value": CHALLENGE_TAB_OVERVIEW_VALUE,
                "challenge_tab_display": CHALLENGE_TAB_OVERVIEW_DISPLAY,
                "code_challenge_tab_value": CODE_CHALLENGE_TAB_VALUE,
                "code_challenge_tab_display": CODE_CHALLENGE_TAB_DISPLAY,
                "challenge_type2_tab_value": CHALLENGE_TYPE2_TAB_VALUE,
                "challenge_type2_tab_display": CHALLENGE_TYPE2_TAB_DISPLAY,
                "code_challenges_type2": [],
                "selected_tokenized_challenge": None,
            })
        
        form = CourseForm(request.POST, request.FILES)
        if form.is_valid():
            course = form.save(commit=False)
            # if you removed fields from the form, set sane defaults here:
            if not getattr(course, "status", None):
                try:
                    course.status = "Active"    # adjust to your choices
                except Exception:
                    pass
            if not getattr(course, "language", None):
                try:
                    course.language = "English" # adjust to your choices
                except Exception:
                    pass

            # Always set the instructor to the current user
            course.instructor = request.user
            course.save()
            messages.success(request, "Course created.")
            return redirect(reverse("instructor-course-edit", args=[course.id]))
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = CourseForm()

    return render(request, "instructor/course_builder.html", {
        "form": form, 
        "course": None, 
        "materials": [],
        "videos": [],
        "lessons": [],
        "active_tab": "general", 
        "tabs": TABS,
        "challenge_tab_value": CHALLENGE_TAB_OVERVIEW_VALUE,
        "challenge_tab_display": CHALLENGE_TAB_OVERVIEW_DISPLAY,
        "code_challenge_tab_value": CODE_CHALLENGE_TAB_VALUE,
        "code_challenge_tab_display": CODE_CHALLENGE_TAB_DISPLAY,
        "challenge_type2_tab_value": CHALLENGE_TYPE2_TAB_VALUE,
        "challenge_type2_tab_display": CHALLENGE_TYPE2_TAB_DISPLAY,
        "code_challenges_type2": [],
        "selected_tokenized_challenge": None,
    })

@instructor_required
def course_edit(request, pk):
    course = get_object_or_404(Course, pk=pk, instructor=request.user)
    
    if request.method == "POST" and request.POST.get("content_type") == "code_challenge_type2":
        lesson_id = request.POST.get("lesson_id")
        challenge_id = request.POST.get("challenge_id")
        force_new = request.POST.get("force_new") == "1"
        challenge_title = request.POST.get("challenge_title", "").strip() or "Code Challenge"
        # Preserve code text exactly - don't strip whitespace/newlines as it affects tokenization
        code_text = request.POST.get("code_text", "")
        if not code_text or not code_text.strip():
            code_text = ""
        blanks_payload = request.POST.get("code_challenge_blanks", "[]")
        try:
            raw_blanks = json.loads(blanks_payload) if blanks_payload else []
        except (json.JSONDecodeError, TypeError):
            raw_blanks = []

        sanitized_blanks = []
        seen_indices = set()
        for entry in raw_blanks:
            if not isinstance(entry, dict):
                continue
            text_value = (entry.get("text") or "").strip()
            word_index_value = entry.get("word_index") if entry.get("word_index") is not None else entry.get("wordIndex")
            token_index_value = entry.get("token_index") if entry.get("token_index") is not None else entry.get("tokenIndex")
            start_value = entry.get("start")
            length_value = entry.get("length")
            assigned_value = (entry.get("assigned") or "").strip()
            
            # Require token_index - it's essential for matching
            if not text_value or token_index_value is None or word_index_value is None or start_value is None or length_value is None:
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(f"Skipping blank due to missing required field. token_index: {token_index_value}, word_index: {word_index_value}, start: {start_value}, length: {length_value}")
                continue
            try:
                word_index = int(word_index_value)
                token_index = int(token_index_value)
                start = int(start_value)
                length = int(length_value)
            except (TypeError, ValueError) as e:
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(f"Skipping blank due to invalid value: {e}")
                continue
            # Use token_index as primary key for deduplication (same as instructor/student view matching)
            # This ensures all selected blanks are saved correctly
            if token_index in seen_indices:
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(f"Skipping duplicate blank with token_index: {token_index}")
                continue
            seen_indices.add(token_index)
            sanitized_blanks.append({
                "token_index": token_index,
                "word_index": word_index,
                "text": text_value,
                "start": start,
                "length": length,
                "assigned": assigned_value,
            })

        try:
            points_value = max(1, int(request.POST.get("challenge_points", "1")))
        except (TypeError, ValueError):
            points_value = 1

        if not lesson_id:
            messages.error(request, "Please select a lesson for the code challenge.")
        elif not code_text:
            messages.error(request, "Code snippet is required to build a code challenge.")
        else:
            lesson = None
            try:
                lesson = Lesson.objects.get(id=lesson_id, course=course)
            except Lesson.DoesNotExist:
                lesson = None

            if not lesson:
                messages.error(request, "Selected lesson not found.")
            elif not sanitized_blanks:
                messages.error(request, "Please select at least one word to turn into a blank in Step 2 before saving the challenge.")
                redirect_url = reverse("instructor-course-edit", args=[course.id]) + f"?tab={CHALLENGE_TYPE2_TAB_VALUE}"
                if challenge_id:
                    redirect_url += f"&type2_challenge_id={challenge_id}"
                return redirect(redirect_url)
            else:
                # Debug: Log how many blanks are being saved
                import logging
                logger = logging.getLogger(__name__)
                logger.info(f"Saving {len(sanitized_blanks)} blanks for challenge. Raw blanks count: {len(raw_blanks)}")
                logger.info(f"Code text length: {len(code_text)}, first 100 chars: {repr(code_text[:100])}")
                logger.info(f"Blanks token_index values: {[b.get('token_index') for b in sanitized_blanks]}")
                
                created_new = False
                challenge = None
                if challenge_id and not force_new:
                    challenge = TokenizedCodeChallenge.objects.filter(id=challenge_id, lesson__course=course).first()
                if challenge:
                    challenge.lesson = lesson
                    challenge.title = challenge_title
                    challenge.code = code_text
                    challenge.points = points_value
                    challenge.blanks = sanitized_blanks
                    challenge.save()
                    messages.success(request, f"Code challenge '{challenge.title}' updated successfully.")
                else:
                    challenge = TokenizedCodeChallenge.objects.create(
                        lesson=lesson,
                        title=challenge_title,
                        code=code_text,
                        points=points_value,
                        blanks=sanitized_blanks,
                    )
                    created_new = True
                    messages.success(request, f"Code challenge '{challenge.title}' created successfully.")
                redirect_id = ''
                if challenge and not created_new:
                    redirect_id = challenge.id
                redirect_url = reverse("instructor-course-edit", args=[course.id]) + f"?tab={CHALLENGE_TYPE2_TAB_VALUE}"
                if redirect_id:
                    redirect_url += f"&type2_challenge_id={redirect_id}"
                return redirect(redirect_url)
        redirect_url = reverse("instructor-course-edit", args=[course.id]) + f"?tab={CHALLENGE_TYPE2_TAB_VALUE}"
        return redirect(redirect_url)
    
    # Handle lessons/content tab
    if request.method == "POST" and (request.GET.get("tab") in ["lessons", "content"] or request.POST.get("tab") in ["lessons", "content"]):
        content_type = request.POST.get("content_type", "")  # 'material', 'video', 'lesson', or 'lesson_quiz'
        
        # Handle materials upload
        if content_type == "material" and "material_file" in request.FILES:
            file = request.FILES.get("material_file")
            title = request.POST.get("material_title", file.name)
            description = request.POST.get("material_description", "")
            
            # Validate file type (only PDF and Word)
            file_ext = file.name.split('.')[-1].lower()
            if file_ext not in ['pdf', 'doc', 'docx']:
                messages.error(request, "Only PDF and Word (.doc, .docx) files are allowed.")
            else:
                CourseMaterial.objects.create(
                    course=course,
                    file=file,
                    title=title,
                    description=description
                )
                messages.success(request, "Material uploaded successfully.")
        
        # Handle video upload
        elif content_type == "video":
            video_file = request.FILES.get("video_file")
            video_url = request.POST.get("video_url", "").strip()
            title = request.POST.get("video_title", "")
            description = request.POST.get("video_description", "")
            
            if not title:
                messages.error(request, "Video title is required.")
            elif not video_file and not video_url:
                messages.error(request, "Either a video file or video URL must be provided.")
            else:
                CourseVideo.objects.create(
                    course=course,
                    video_file=video_file if video_file else None,
                    video_url=video_url if video_url else None,
                    title=title,
                    description=description
                )
                messages.success(request, "Video uploaded successfully.")
        
        # Handle lesson creation/editing
        elif content_type == "lesson":
            lesson_id = request.POST.get("lesson_id")
            title = request.POST.get("lesson_title", "").strip()
            content = request.POST.get("lesson_content", "").strip()
            code_snippets = request.POST.get("lesson_code_snippets", "").strip()
            code_functionality = request.POST.get("lesson_code_functionality", "").strip()
            video_url = request.POST.get("lesson_video_url", "").strip()
            video_file = request.FILES.get("lesson_video_file")
            pdf_file = request.FILES.get("lesson_pdf_download")
            
            if not title:
                messages.error(request, "Lesson title is required.")
            elif not content:
                messages.error(request, "Lesson content (paragraph) is required.")
            else:
                if lesson_id:
                    # Edit existing lesson
                    try:
                        lesson = Lesson.objects.get(id=lesson_id, course=course)
                        lesson.title = title
                        lesson.content = content
                        lesson.code_snippets = code_snippets if code_snippets else None
                        lesson.code_functionality = code_functionality if code_functionality else None
                        lesson.video_url = video_url if video_url else None
                        if video_file:
                            lesson.video_file = video_file
                        if pdf_file:
                            lesson.pdf_download = pdf_file
                        lesson.save()
                        messages.success(request, f"Lesson '{title}' updated successfully.")
                        # Redirect back to lessons tab
                        tab = request.GET.get("tab") or request.POST.get("tab") or "lessons"
                        return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={tab}")
                    except Lesson.DoesNotExist:
                        messages.error(request, "Lesson not found.")
                else:
                    # Create new lesson
                    lesson = Lesson.objects.create(
                        course=course,
                        title=title,
                        content=content,
                        code_snippets=code_snippets if code_snippets else None,
                        code_functionality=code_functionality if code_functionality else None,
                        video_url=video_url if video_url else None,
                        video_file=video_file if video_file else None,
                        pdf_download=pdf_file if pdf_file else None
                    )
                    messages.success(request, f"Lesson '{title}' created successfully.")
                    # Redirect back to lessons tab
                    tab = request.GET.get("tab") or request.POST.get("tab") or "lessons"
                    return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={tab}")
        
        # Handle lesson quiz creation/editing
        elif content_type == "lesson_quiz":
            lesson_id = request.POST.get("lesson_id")
            quiz_id = request.POST.get("quiz_id")
            quiz_title = request.POST.get("quiz_title", "").strip()
            quiz_description = request.POST.get("quiz_description", "").strip()
            time_limit_minutes = request.POST.get("time_limit_minutes", "30")
            is_active = request.POST.get("quiz_is_active", "1") == "1"
            
            if not lesson_id:
                messages.error(request, "Lesson ID is required.")
            elif not quiz_title:
                messages.error(request, "Quiz title is required.")
            else:
                try:
                    lesson = Lesson.objects.get(id=lesson_id, course=course)
                    try:
                        time_limit_int = int(time_limit_minutes)
                        
                        if quiz_id:
                            # Edit existing quiz
                            try:
                                quiz = LessonQuiz.objects.get(id=quiz_id, lesson=lesson)
                                quiz.title = quiz_title
                                quiz.description = quiz_description
                                quiz.time_limit_minutes = time_limit_int
                                quiz.is_active = is_active
                                quiz.save()
                                
                                # Delete existing questions
                                quiz.questions.all().delete()
                                
                                # Add new questions
                                _add_quiz_questions(request, quiz, lesson_id)
                                
                                messages.success(request, f"Quiz '{quiz_title}' updated successfully.")
                                
                                # Create notifications for enrolled students
                                from .signals import create_quiz_notification_manual
                                create_quiz_notification_manual(course, quiz, is_edit=True)
                            except LessonQuiz.DoesNotExist:
                                messages.error(request, "Quiz not found.")
                        else:
                            # Create new quiz
                            quiz = LessonQuiz.objects.create(
                                lesson=lesson,
                                title=quiz_title,
                                description=quiz_description,
                                time_limit_minutes=time_limit_int,
                                is_active=is_active
                            )
                            
                            # Add questions
                            _add_quiz_questions(request, quiz, lesson_id)
                            
                            messages.success(request, f"Quiz '{quiz_title}' created successfully.")
                            
                            # Create notifications for enrolled students
                            from .signals import create_quiz_notification_manual
                            create_quiz_notification_manual(course, quiz)
                            
                            # Redirect back to lessons tab (or course manager if coming from quick-add)
                            if request.GET.get("add_quiz") or request.GET.get("edit_quiz"):
                                return redirect(reverse("instructor-courses"))
                            tab = request.GET.get("tab") or request.POST.get("tab") or "lessons"
                            return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={tab}")
                    except ValueError:
                        messages.error(request, "Time limit must be a valid number.")
                except Lesson.DoesNotExist:
                    messages.error(request, "Lesson not found.")
        
        tab = request.GET.get("tab") or request.POST.get("tab") or "content"
        lesson_id_param = request.GET.get("lesson_id") or request.POST.get("lesson_id")
        if lesson_id_param:
            return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={tab}&lesson_id={lesson_id_param}")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={tab}")
    
    # Handle quiz creation/editing (separate quizzes tab)
    if request.method == "POST" and (request.GET.get("tab") == "quizzes" or request.POST.get("tab") == "quizzes"):
        # Check if this is a quiz submission
        content_type = request.POST.get("content_type", "")
        if content_type == "lesson_quiz":
            # Handle lesson quiz creation/editing
            # Check both lesson_id (hidden field) and lesson_id_select (dropdown)
            lesson_id = request.POST.get("lesson_id") or request.POST.get("lesson_id_select")
            quiz_id = request.POST.get("quiz_id")
            quiz_title = request.POST.get("quiz_title", "").strip()
            quiz_description = request.POST.get("quiz_description", "").strip()
            time_limit_minutes = request.POST.get("time_limit_minutes", "30")
            is_active = request.POST.get("quiz_is_active", "1") == "1"
            
            if not lesson_id:
                messages.error(request, "Lesson ID is required.")
            elif not quiz_title:
                messages.error(request, "Quiz title is required.")
            else:
                try:
                    lesson = Lesson.objects.get(id=lesson_id, course=course)
                    try:
                        time_limit_int = int(time_limit_minutes)
                        
                        if quiz_id:
                            # Edit existing quiz
                            try:
                                quiz = LessonQuiz.objects.get(id=quiz_id, lesson=lesson)
                                quiz.title = quiz_title
                                quiz.description = quiz_description
                                quiz.time_limit_minutes = time_limit_int
                                quiz.is_active = is_active
                                quiz.save()
                                
                                # Delete existing questions
                                quiz.questions.all().delete()
                                
                                # Add new questions
                                _add_quiz_questions(request, quiz, lesson_id)
                                
                                messages.success(request, f"Quiz '{quiz_title}' updated successfully.")
                                
                                # Create notifications for enrolled students
                                from .signals import create_quiz_notification_manual
                                create_quiz_notification_manual(course, quiz, is_edit=True)
                            except LessonQuiz.DoesNotExist:
                                messages.error(request, "Quiz not found.")
                        else:
                            # Create new quiz
                            quiz = LessonQuiz.objects.create(
                                lesson=lesson,
                                title=quiz_title,
                                description=quiz_description,
                                time_limit_minutes=time_limit_int,
                                is_active=is_active
                            )
                            
                            # Add questions
                            _add_quiz_questions(request, quiz, lesson_id)
                            
                            messages.success(request, f"Quiz '{quiz_title}' created successfully.")
                            
                            # Create notifications for enrolled students
                            from .signals import create_quiz_notification_manual
                            create_quiz_notification_manual(course, quiz)
                            
                            # Redirect back to quizzes tab
                            tab = request.GET.get("tab") or request.POST.get("tab") or "quizzes"
                            return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={tab}")
                    except ValueError:
                        messages.error(request, "Time limit must be a valid number.")
                except Lesson.DoesNotExist:
                    messages.error(request, "Lesson not found.")
        
        tab = request.GET.get("tab") or request.POST.get("tab") or "quizzes"
        return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={tab}")
    
    # Handle code challenge creation/editing
    if request.method == "POST" and (request.GET.get("tab") == CODE_CHALLENGE_TAB_VALUE or request.POST.get("tab") == CODE_CHALLENGE_TAB_VALUE):
        content_type = request.POST.get("content_type", "")
        if content_type == "code_challenge":
            challenge_id = request.POST.get("challenge_id")
            challenge_title = request.POST.get("challenge_title", "").strip()
            challenge_instructions = request.POST.get("challenge_instructions", "").strip()
            max_attempts_raw = request.POST.get("max_attempts", "3")
            points_raw = request.POST.get("points", "100")
            timer_minutes_raw = request.POST.get("timer_minutes", "0")
            timer_required_raw = request.POST.get("timer_required")
            challenge_is_active = request.POST.get("challenge_is_active", "1") == "1"
            lesson_id = request.POST.get("lesson_id") or request.POST.get("challenge_lesson_id") or request.POST.get("lessonSelect")
            phrases_payload = request.POST.get("phrases_data", "[]")

            try:
                max_attempts = max(1, int(max_attempts_raw))
            except ValueError:
                max_attempts = 3

            try:
                points = max(0, int(points_raw))
            except ValueError:
                points = 100

            try:
                timer_minutes = max(0, int(timer_minutes_raw))
            except ValueError:
                timer_minutes = 0

            timer_required = timer_required_raw == "1"

            phrases_data = []
            try:
                raw_phrases = json.loads(phrases_payload)
            except json.JSONDecodeError:
                raw_phrases = []

            for phrase_data in raw_phrases:
                text_value = (phrase_data.get("text") or "").strip()
                if not text_value:
                    continue
                color_value = phrase_data.get("color") or "#FBBF24"
                hint_value = phrase_data.get("hint", "").strip()
                or_group_value = (phrase_data.get("or_group") or "").strip()
                phrases_data.append({
                    "text": text_value,
                    "color": color_value,
                    "hint": hint_value,
                    "or_group": or_group_value,
                })

            lesson = None
            if lesson_id:
                try:
                    lesson = Lesson.objects.get(id=lesson_id, course=course)
                except Lesson.DoesNotExist:
                    lesson = None

            if not lesson:
                messages.error(request, "Please select a lesson for the challenge.")
            elif not challenge_title:
                messages.error(request, "Code challenge title is required.")
            elif not phrases_data:
                messages.error(request, "Please add at least one phrase to the challenge.")
            elif timer_required and timer_minutes <= 0:
                messages.error(request, "Please set a timer duration when requiring a timer.")
            else:
                is_edit = False
                challenge = None
                if challenge_id:
                    challenge = CodeChallenge.objects.filter(id=challenge_id, course=course).first()
                if challenge:
                    is_edit = True
                else:
                    challenge = CodeChallenge(course=course)

                challenge.title = challenge_title
                challenge.instructions = challenge_instructions
                challenge.max_attempts = max_attempts
                challenge.points = points
                challenge.is_active = challenge_is_active
                challenge.timer_minutes = timer_minutes
                challenge.timer_required = timer_required
                challenge.lesson = lesson
                challenge.course = lesson.course
                challenge.save()

                challenge.phrases.all().delete()
                for idx, phrase_item in enumerate(phrases_data):
                    CodePhrase.objects.create(
                        challenge=challenge,
                        text=phrase_item["text"],
                        color=phrase_item["color"],
                        order=idx,
                        hint=phrase_item["hint"],
                        or_group=phrase_item["or_group"],
                    )

                from .signals import create_code_challenge_notification
                create_code_challenge_notification(course, challenge, is_edit=is_edit)
                messages.success(request, f"Code challenge '{challenge.title}' saved.")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={CODE_CHALLENGE_TAB_VALUE}")

    # Handle assignment creation/editing
    if request.method == "POST" and (request.GET.get("tab") == "add assignment" or request.POST.get("tab") == "add assignment"):
        # Check if this is a quiz submission
        content_type = request.POST.get("content_type", "")
        if content_type == "lesson_quiz":
            # Handle lesson quiz creation/editing
            lesson_id = request.POST.get("lesson_id")
            quiz_id = request.POST.get("quiz_id")
            quiz_title = request.POST.get("quiz_title", "").strip()
            quiz_description = request.POST.get("quiz_description", "").strip()
            time_limit_minutes = request.POST.get("time_limit_minutes", "30")
            is_active = request.POST.get("quiz_is_active", "1") == "1"
            
            if not lesson_id:
                messages.error(request, "Lesson ID is required.")
            elif not quiz_title:
                messages.error(request, "Quiz title is required.")
            else:
                try:
                    lesson = Lesson.objects.get(id=lesson_id, course=course)
                    try:
                        time_limit_int = int(time_limit_minutes)
                        
                        if quiz_id:
                            # Edit existing quiz
                            try:
                                quiz = LessonQuiz.objects.get(id=quiz_id, lesson=lesson)
                                quiz.title = quiz_title
                                quiz.description = quiz_description
                                quiz.time_limit_minutes = time_limit_int
                                quiz.is_active = is_active
                                quiz.save()
                                
                                # Delete existing questions
                                quiz.questions.all().delete()
                                
                                # Add new questions
                                _add_quiz_questions(request, quiz, lesson_id)
                                
                                messages.success(request, f"Quiz '{quiz_title}' updated successfully.")
                                
                                # Create notifications for enrolled students
                                from .signals import create_quiz_notification_manual
                                create_quiz_notification_manual(course, quiz, is_edit=True)
                            except LessonQuiz.DoesNotExist:
                                messages.error(request, "Quiz not found.")
                        else:
                            # Create new quiz
                            quiz = LessonQuiz.objects.create(
                                lesson=lesson,
                                title=quiz_title,
                                description=quiz_description,
                                time_limit_minutes=time_limit_int,
                                is_active=is_active
                            )
                            
                            # Add questions
                            _add_quiz_questions(request, quiz, lesson_id)
                            
                            messages.success(request, f"Quiz '{quiz_title}' created successfully.")
                            
                            # Create notifications for enrolled students
                            from .signals import create_quiz_notification_manual
                            create_quiz_notification_manual(course, quiz)
                            
                            # Redirect to course manager if coming from quick-add
                            if request.GET.get("add_quiz") or request.GET.get("edit_quiz"):
                                return redirect(reverse("instructor-courses"))
                    except ValueError:
                        messages.error(request, "Time limit must be a valid number.")
                except Lesson.DoesNotExist:
                    messages.error(request, "Lesson not found.")
            
            # Redirect to course manager if coming from quick-add, otherwise go back to lessons tab
            if request.GET.get("add_quiz") or request.GET.get("edit_quiz"):
                return redirect(reverse("instructor-courses"))
            # Redirect back to lessons tab after successful quiz save
            return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=lessons")
        
        # Handle assignment creation/editing (original code)
        from django.utils.dateparse import parse_datetime
        assignment_id = request.POST.get("assignment_id")
        lesson_id = request.POST.get("lesson_id", "").strip()
        title = request.POST.get("assignment_title", "").strip()
        assignment_type = request.POST.get("assignment_type", "file_upload")
        instructions = request.POST.get("assignment_instructions", "").strip()
        instructor_pdf = request.FILES.get("instructor_pdf")
        quiz_id = request.POST.get("assignment_quiz_id", "").strip()
        due_date_str = request.POST.get("due_date", "").strip()
        max_score = request.POST.get("max_score", "100")
        
        if not lesson_id:
            messages.error(request, "Please select a lesson for this assignment.")
        elif not title:
            messages.error(request, "Assignment title is required.")
        elif not due_date_str:
            messages.error(request, "Due date is required.")
        else:
            try:
                lesson = Lesson.objects.get(id=lesson_id, course=course)
                
                # Check if lesson already has an assignment
                existing_assignment = None
                try:
                    existing_assignment = Assignment.objects.get(lesson=lesson)
                except Assignment.DoesNotExist:
                    pass
                
                # Parse datetime from form input (format: YYYY-MM-DDTHH:MM)
                try:
                    from datetime import datetime
                    due_date = datetime.strptime(due_date_str, '%Y-%m-%dT%H:%M')
                    # Make it timezone-aware if needed
                    from django.utils import timezone
                    if timezone.is_naive(due_date):
                        due_date = timezone.make_aware(due_date)
                except ValueError:
                    messages.error(request, "Invalid due date format.")
                    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=add assignment")
                
                if not due_date:
                    messages.error(request, "Invalid due date format.")
                    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=add assignment")
                else:
                    try:
                        max_score_int = int(max_score)
                        
                        quiz_obj = None
                        if assignment_type == "quiz" and quiz_id:
                            try:
                                quiz_obj = LessonQuiz.objects.get(id=quiz_id, lesson=lesson)
                            except LessonQuiz.DoesNotExist:
                                messages.error(request, "Selected quiz not found.")
                                return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=add assignment")
                        
                        if assignment_id and existing_assignment and int(assignment_id) == existing_assignment.id:
                            # Edit existing assignment
                            existing_assignment.title = title
                            existing_assignment.assignment_type = assignment_type
                            existing_assignment.instructions = instructions
                            existing_assignment.due_date = due_date
                            existing_assignment.max_score = max_score_int
                            if instructor_pdf:
                                existing_assignment.instructor_pdf = instructor_pdf
                            if quiz_obj:
                                existing_assignment.quiz = quiz_obj
                            existing_assignment.save()
                            messages.success(request, f"Assignment '{title}' updated successfully.")
                            
                            # Create notification for enrolled students
                            from .signals import create_assignment_notification
                            create_assignment_notification(course, existing_assignment, is_edit=True)
                        else:
                            if existing_assignment:
                                messages.error(request, f"Lesson '{lesson.title}' already has an assignment. Please edit the existing one.")
                            else:
                                # Create new assignment
                                assignment = Assignment.objects.create(
                                    lesson=lesson,
                                    title=title,
                                    assignment_type=assignment_type,
                                    instructions=instructions,
                                    instructor_pdf=instructor_pdf if instructor_pdf else None,
                                    quiz=quiz_obj if quiz_obj else None,
                                    due_date=due_date,
                                    max_score=max_score_int
                                )
                                messages.success(request, f"Assignment '{title}' created successfully.")
                                
                                # Create notification for enrolled students
                                from .signals import create_assignment_notification
                                create_assignment_notification(course, assignment)
                                
                                # Redirect to course manager if coming from quick-add
                                if request.GET.get("add_assignment") or request.GET.get("edit_assignment"):
                                    return redirect(reverse("instructor-courses"))
                    except ValueError:
                        messages.error(request, "Max score must be a valid number.")
            except Lesson.DoesNotExist:
                messages.error(request, "Selected lesson not found.")
        
        # Redirect to course manager if coming from quick-add, otherwise stay on add assignment tab
        if request.GET.get("add_assignment") or request.GET.get("edit_assignment"):
            return redirect(reverse("instructor-courses"))
        return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=add assignment")
    
    # Handle course quiz creation/editing (removed - not needed)
    if False and request.method == "POST" and (request.GET.get("tab") == "quizzes" or request.POST.get("tab") == "quizzes"):
        quiz_type = request.POST.get("quiz_type", "google_forms")  # 'google_forms' or 'platform'
        
        if quiz_type == "platform":
            # Handle platform quiz creation
            platform_quiz_id = request.POST.get("platform_quiz_id")
            title = request.POST.get("platform_quiz_title", "").strip()
            description = request.POST.get("platform_quiz_description", "").strip()
            time_limit = request.POST.get("platform_time_limit_minutes", "30")
            is_active = request.POST.get("platform_is_active") == "on"
            
            if not title:
                messages.error(request, "Quiz title is required.")
            else:
                try:
                    time_limit_int = int(time_limit)
                    if platform_quiz_id:
                        # Edit existing platform quiz
                        try:
                            quiz = PlatformQuiz.objects.get(id=platform_quiz_id, course=course)
                            quiz.title = title
                            quiz.description = description
                            quiz.time_limit_minutes = time_limit_int
                            quiz.is_active = is_active
                            quiz.save()
                            messages.success(request, f"Quiz '{title}' updated successfully.")
                        except PlatformQuiz.DoesNotExist:
                            messages.error(request, "Quiz not found.")
                    else:
                        # Create new platform quiz
                        quiz = PlatformQuiz.objects.create(
                            course=course,
                            title=title,
                            description=description,
                            time_limit_minutes=time_limit_int,
                            is_active=is_active
                        )
                        messages.success(request, f"Quiz '{title}' created successfully. Now add questions below.")
                        
                        # Create notification for enrolled students
                        from .signals import create_quiz_notification_manual
                        create_quiz_notification_manual(course, quiz)
                except ValueError:
                    messages.error(request, "Time limit must be a valid number.")
        else:
            # Handle Google Forms quiz (existing logic)
            quiz_id = request.POST.get("quiz_id")
            title = request.POST.get("quiz_title", "").strip()
            description = request.POST.get("quiz_description", "").strip()
            google_form_url = request.POST.get("google_form_url", "").strip()
            time_limit = request.POST.get("time_limit_minutes", "30")
            is_active = request.POST.get("is_active") == "on"
            
            if not title or not google_form_url:
                messages.error(request, "Quiz title and Google Form URL are required.")
            else:
                try:
                    time_limit_int = int(time_limit)
                    if quiz_id:
                        # Edit existing quiz
                        try:
                            quiz = CourseQuiz.objects.get(id=quiz_id, course=course)
                            quiz.title = title
                            quiz.description = description
                            quiz.google_form_url = google_form_url
                            quiz.time_limit_minutes = time_limit_int
                            quiz.is_active = is_active
                            quiz.save()
                            messages.success(request, f"Quiz '{title}' updated successfully.")
                        except CourseQuiz.DoesNotExist:
                            messages.error(request, "Quiz not found.")
                    else:
                        # Create new quiz
                        CourseQuiz.objects.create(
                            course=course,
                            title=title,
                            description=description,
                            google_form_url=google_form_url,
                            time_limit_minutes=time_limit_int,
                            is_active=is_active
                        )
                        messages.success(request, f"Quiz '{title}' created successfully.")
                except ValueError:
                    messages.error(request, "Time limit must be a valid number.")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=quizzes")
    
    # Handle course badge creation/editing (removed - not needed)
    if False and request.method == "POST" and (request.GET.get("tab") == "badges" or request.POST.get("tab") == "badges"):
        badge_name = request.POST.get("badge_name", "").strip()
        badge_description = request.POST.get("badge_description", "").strip()
        badge_icon = request.POST.get("badge_icon", "award").strip()
        badge_color = request.POST.get("badge_color", "gold").strip()
        
        if not badge_name:
            messages.error(request, "Badge name is required.")
        else:
            # Create or update badge (one badge per course)
            badge, created = CourseBadge.objects.get_or_create(
                course=course,
                defaults={
                    'name': badge_name,
                    'description': badge_description,
                    'icon': badge_icon,
                    'color': badge_color
                }
            )
            if not created:
                # Update existing badge
                badge.name = badge_name
                badge.description = badge_description
                badge.icon = badge_icon
                badge.color = badge_color
                badge.save()
                messages.success(request, f"Badge '{badge_name}' updated successfully.")
            else:
                messages.success(request, f"Badge '{badge_name}' created successfully.")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=badges")
    
    # Handle regular form submission (only for General tab)
    if request.method == "POST":
        # Only process general form if it's the general tab and not a quiz/assignment/lesson submission
        tab = request.GET.get("tab") or request.POST.get("tab") or "general"
        content_type = request.POST.get("content_type", "")
        
        # Skip general form validation if this is a quiz, assignment, lesson, material, or video submission
        if tab == "general" and not content_type:
            form = CourseForm(request.POST, request.FILES, instance=course)
            if form.is_valid():
                form.save()
                messages.success(request, "Course saved.")
                return redirect(reverse("instructor-course-edit", args=[course.id]))
            else:
                messages.error(request, "Please fix the errors below.")
        elif content_type:
            # This is a content submission (quiz, assignment, lesson, etc.) - don't validate general form
            form = CourseForm(instance=course)
        else:
            # Default: don't validate if not general tab
            form = CourseForm(instance=course)
    else:
        form = CourseForm(instance=course)

    active = (request.GET.get("tab") or "general").lower().replace('-', ' ')
    
    # Check if General section is complete (course exists and has required fields)
    general_complete = False
    if course:
        # Check if required fields are filled
        if course.title and course.description and course.title.strip() and course.description.strip():
            general_complete = True
    
    # If trying to access non-General tab without completing General, redirect to General with error
    if active != "general" and not general_complete:
        messages.error(request, "Please complete the General section (Course title and description) before accessing other sections.")
        active = "general"
    
    materials = CourseMaterial.objects.filter(course=course) if course else []
    videos = CourseVideo.objects.filter(course=course) if course else []
    quizzes = CourseQuiz.objects.filter(course=course) if course else []
    platform_quizzes = PlatformQuiz.objects.filter(course=course).prefetch_related('questions__options') if course else []
    
    # Get course badge if it exists
    course_badge = None
    if course:
        try:
            course_badge = CourseBadge.objects.get(course=course)
        except CourseBadge.DoesNotExist:
            pass
    
    # Get lesson quizzes for existing lessons (for editing)
    lessons = Lesson.objects.filter(course=course).order_by("id").prefetch_related('lesson_quizzes__questions__options') if course else []
    lesson_quizzes_data = {}
    if course:
        for lesson in lessons:
            lesson_quizzes = lesson.lesson_quizzes.all()
            if lesson_quizzes.exists():
                quiz = lesson_quizzes.first()  # Get first quiz if multiple exist
                lesson_quizzes_data[str(lesson.id)] = {
                    'quiz_id': quiz.id,
                    'quiz_title': quiz.title,
                    'quiz_description': quiz.description or '',
                    'time_limit_minutes': quiz.time_limit_minutes,
                    'is_active': quiz.is_active,
                    'questions': []
                }
                # Get questions for this quiz
                questions = quiz.questions.all().order_by('order')
                for question in questions:
                    question_data = {
                        'id': question.id,
                        'question_text': question.question_text,
                        'question_type': question.question_type,
                        'correct_answer': question.correct_answer,
                        'points': question.points,
                        'order': question.order,
                        'options': []
                    }
                    if question.question_type == 'multiple_choice':
                        options = question.options.all().order_by('order')
                        for option in options:
                            question_data['options'].append({
                                'id': option.id,
                                'option_text': option.option_text,
                                'option_letter': option.option_letter,
                                'order': option.order
                            })
                    lesson_quizzes_data[str(lesson.id)]['questions'].append(question_data)
    
    lesson_quizzes_json = json.dumps(lesson_quizzes_data) if lesson_quizzes_data else '{}'
    
    # Get assignments for the course
    assignments = []
    if course:
        assignments = Assignment.objects.filter(lesson__course=course).select_related('lesson', 'quiz')

    # Get code challenges for the course
    code_challenges = CodeChallenge.objects.filter(course=course).prefetch_related('phrases') if course else []
    code_challenges_data = []
    for challenge in code_challenges:
        phrases = []
        for phrase in challenge.phrases.all():
            phrases.append({
                "id": phrase.id,
                "text": phrase.text,
                "color": phrase.color,
                "hint": phrase.hint,
                "order": phrase.order,
                "or_group": phrase.or_group,
            })
        code_challenges_data.append({
            "id": challenge.id,
            "title": challenge.title,
            "instructions": challenge.instructions,
            "max_attempts": challenge.max_attempts,
            "points": challenge.points,
            "timer_minutes": challenge.timer_minutes,
            "timer_required": challenge.timer_required,
            "lesson_id": challenge.lesson.id if challenge.lesson else None,
            "lesson_title": challenge.lesson.title if challenge.lesson else "",
            "is_active": challenge.is_active,
            "phrases": phrases,
        })
    code_challenges_json = json.dumps(code_challenges_data) if code_challenges_data else "[]"

    code_challenges_type2 = TokenizedCodeChallenge.objects.filter(lesson__course=course).select_related('lesson').order_by('-created_at') if course else TokenizedCodeChallenge.objects.none()
    selected_tokenized_challenge = None
    type2_challenge_id_param = request.GET.get("type2_challenge_id") or request.POST.get("type2_challenge_id")
    if type2_challenge_id_param and course:
        try:
            selected_tokenized_challenge = TokenizedCodeChallenge.objects.select_related('lesson').get(id=type2_challenge_id_param, lesson__course=course)
        except TokenizedCodeChallenge.DoesNotExist:
            selected_tokenized_challenge = None
    
    # Check if there are lessons (required for Add Assignment tab)
    has_lessons = lessons.exists() if course else False
    
    # Get selected lesson for quiz editing (if lesson_id is in URL)
    selected_lesson = None
    lesson_id_param = request.GET.get("lesson_id")
    if lesson_id_param and course:
        try:
            selected_lesson = Lesson.objects.get(id=lesson_id_param, course=course)
        except Lesson.DoesNotExist:
            pass
    
    # Get quick-add parameters
    lesson_id_param = request.GET.get("lesson_id")
    add_quiz = request.GET.get("add_quiz")
    add_assignment = request.GET.get("add_assignment")
    edit_quiz_id = request.GET.get("edit_quiz")
    edit_assignment_id = request.GET.get("edit_assignment")
    
    # If quick-add is requested, switch to appropriate tab
    if add_quiz or edit_quiz_id:
        active = "quizzes"
    elif add_assignment or edit_assignment_id:
        active = "add assignment"
    
    return render(request, "instructor/course_builder.html", {
        "form": form,
        "course": course,
        "lessons": lessons,
        "assignments": assignments,
        "materials": materials,
        "videos": videos,
        "quizzes": quizzes,
        "platform_quizzes": platform_quizzes,
        "course_badge": course_badge,
        "lesson_quizzes_json": lesson_quizzes_json,
        "active_tab": active,
        "tabs": TABS,
        "challenge_tab_value": CHALLENGE_TAB_OVERVIEW_VALUE,
        "challenge_tab_display": CHALLENGE_TAB_OVERVIEW_DISPLAY,
        "code_challenge_tab_value": CODE_CHALLENGE_TAB_VALUE,
        "code_challenge_tab_display": CODE_CHALLENGE_TAB_DISPLAY,
        "general_complete": general_complete,
        "has_lessons": has_lessons,
        "selected_lesson": selected_lesson,
        "quick_add_lesson_id": lesson_id_param,
        "quick_add_quiz": add_quiz,
        "quick_add_assignment": add_assignment,
        "quick_edit_quiz_id": edit_quiz_id,
        "code_challenges": code_challenges,
        "code_challenges_json": code_challenges_json,
        "code_challenges_type2": code_challenges_type2,
        "selected_tokenized_challenge": selected_tokenized_challenge,
        "challenge_type2_tab_value": CHALLENGE_TYPE2_TAB_VALUE,
        "challenge_type2_tab_display": CHALLENGE_TYPE2_TAB_DISPLAY,
        "quick_edit_assignment_id": edit_assignment_id,
    })


@instructor_required
@require_POST
def delete_material(request, material_id):
    """Delete a course material - only instructor or admin can delete"""
    material = get_object_or_404(CourseMaterial, pk=material_id)
    course = material.course
    
    # Verify the user is the instructor of this course or is admin/staff
    if course.instructor != request.user and request.user.role != 'admin' and not request.user.is_staff and not request.user.is_superuser:
        messages.error(request, "You don't have permission to delete this material.")
        # Redirect based on where the request came from
        if request.GET.get('from') == 'course':
            from django.utils.text import slugify
            return redirect(reverse("course", args=[slugify(course.title, allow_unicode=True), course.id]))
        return redirect(reverse("instructor-course-edit", args=[course.id]))
    
    material.file.delete()  # Delete the file from storage
    material.delete()
    messages.success(request, "Material deleted successfully.")
    
    # Redirect based on where the request came from
    if request.GET.get('from') == 'course':
        from django.utils.text import slugify
        return redirect(reverse("course", args=[slugify(course.title, allow_unicode=True), course.id]))
    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=materials")


@instructor_required
@require_POST
def delete_video(request, video_id):
    """Delete a course video - only instructor can delete"""
    video = get_object_or_404(CourseVideo, pk=video_id)
    course = video.course
    
    # Verify the user is the instructor of this course
    if course.instructor != request.user:
        messages.error(request, "You don't have permission to delete this video.")
        return redirect(reverse("instructor-course-edit", args=[course.id]))
    
    if video.video_file:
        video.video_file.delete()  # Delete the file from storage
    video.delete()
    messages.success(request, "Video deleted successfully.")
    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=media")


@instructor_required
def course_materials_view(request, pk):
    """Display all materials for a course"""
    course = get_object_or_404(Course, pk=pk, instructor=request.user)
    materials = CourseMaterial.objects.filter(course=course)
    
    return render(request, "instructor/course_materials.html", {
        "course": course,
        "materials": materials,
    })


@instructor_required
@require_POST
def delete_quiz(request, quiz_id):
    """Delete a course quiz - only instructor can delete"""
    quiz = get_object_or_404(CourseQuiz, pk=quiz_id)
    course = quiz.course
    
    # Verify the user is the instructor of this course
    if course.instructor != request.user and request.user.role != 'admin' and not request.user.is_staff and not request.user.is_superuser:
        messages.error(request, "You don't have permission to delete this quiz.")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=quizzes")
    
    quiz.delete()
    messages.success(request, "Quiz deleted successfully.")
    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=quizzes")


@instructor_required
@require_POST
def delete_lesson_quiz(request, quiz_id):
    """Delete a lesson quiz (LessonQuiz) - only instructor can delete"""
    from .models import LessonQuiz
    quiz = get_object_or_404(LessonQuiz, pk=quiz_id)
    course = quiz.lesson.course
    
    # Verify the user is the instructor of this course
    if course.instructor != request.user and request.user.role != 'admin' and not request.user.is_staff and not request.user.is_superuser:
        messages.error(request, "You don't have permission to delete this quiz.")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=add assignment")
    
    quiz_title = quiz.title
    quiz.delete()
    messages.success(request, f"Quiz '{quiz_title}' deleted successfully.")
    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=add assignment")


@instructor_required
@require_POST
def delete_code_challenge(request, challenge_id):
    """Delete a code challenge - only the course instructor may delete"""
    challenge = get_object_or_404(CodeChallenge, pk=challenge_id)
    course = challenge.course
    if course.instructor != request.user and request.user.role != 'admin' and not request.user.is_staff and not request.user.is_superuser:
        messages.error(request, "You don't have permission to delete this code challenge.")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={CODE_CHALLENGE_TAB_VALUE}")

    title = challenge.title
    challenge.delete()
    messages.success(request, f"Code challenge '{title}' deleted successfully.")
    return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={CODE_CHALLENGE_TAB_VALUE}")


@instructor_required
@require_POST
def delete_tokenized_code_challenge(request, challenge_id):
    """Delete a type 2 code challenge - only the instructor may delete"""
    challenge = get_object_or_404(TokenizedCodeChallenge, pk=challenge_id)
    course = challenge.lesson.course
    if course.instructor != request.user and request.user.role != 'admin' and not request.user.is_staff and not request.user.is_superuser:
        messages.error(request, "You don't have permission to delete this code challenge.")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={CHALLENGE_TYPE2_TAB_VALUE}")

    title = challenge.title
    challenge.delete()
    messages.success(request, f"Code challenge '{title}' deleted successfully.")
    return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab={CHALLENGE_TYPE2_TAB_VALUE}")


@instructor_required
def send_message(request, course_id):
    """Send a message to a student enrolled in the course"""
    course = get_object_or_404(Course, pk=course_id, instructor=request.user)
    
    if request.method == "POST":
        recipient_id = request.POST.get("recipient_id")
        subject = request.POST.get("subject", "").strip()
        message_text = request.POST.get("message", "").strip()
        attachment_file = request.FILES.get("attachment")
        link = request.POST.get("link", "").strip()
        
        if not recipient_id or not subject or not message_text:
            messages.error(request, "Recipient, subject, and message are required.")
        else:
            try:
                from django.contrib.auth import get_user_model
                User = get_user_model()
                recipient = User.objects.get(id=recipient_id)
                
                # Verify student is enrolled
                if not Enrollment.objects.filter(course=course, student=recipient).exists():
                    messages.error(request, "Selected student is not enrolled in this course.")
                else:
                    CourseMessage.objects.create(
                        course=course,
                        sender=request.user,
                        recipient=recipient,
                        subject=subject,
                        message=message_text,
                        attachment=attachment_file if attachment_file else None,
                        link=link if link else None
                    )
                    messages.success(request, f"Message sent to {recipient.username} successfully.")
            except User.DoesNotExist:
                messages.error(request, "Selected recipient not found.")
    
    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=messages")


@instructor_required
@require_POST
def delete_lesson(request, course_id, lesson_id):
    """Delete a lesson - only instructor can delete"""
    course = get_object_or_404(Course, pk=course_id, instructor=request.user)
    lesson = get_object_or_404(Lesson, pk=lesson_id, course=course)
    lesson_title = lesson.title
    
    # Delete associated files
    if lesson.video_file:
        lesson.video_file.delete()
    if lesson.pdf_download:
        lesson.pdf_download.delete()
    
    lesson.delete()
    messages.success(request, f"Lesson '{lesson_title}' has been deleted.")
    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=lessons")


@instructor_required
@require_POST
def delete_course(request, pk):
    """Delete a course - only instructor can delete"""
    course = get_object_or_404(Course, pk=pk, instructor=request.user)
    course_title = course.title
    course.delete()
    messages.success(request, f"Course '{course_title}' has been deleted.")
    return redirect(reverse("instructor-courses"))


@instructor_required
def quick_add_quiz(request, course_id):
    """Quick add quiz from Course Manager - redirects to course edit with quiz form"""
    course = get_object_or_404(Course, pk=course_id, instructor=request.user)
    lesson_id = request.GET.get("lesson_id")
    if lesson_id:
        return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab=add assignment&lesson_id={lesson_id}&add_quiz=1")
    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=add assignment&add_quiz=1")


@instructor_required
def quick_add_assignment(request, course_id):
    """Quick add assignment from Course Manager - redirects to course edit with assignment form"""
    course = get_object_or_404(Course, pk=course_id, instructor=request.user)
    lesson_id = request.GET.get("lesson_id")
    if lesson_id:
        return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab=add assignment&lesson_id={lesson_id}&add_assignment=1")
    return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=add assignment&add_assignment=1")


@instructor_required
def quick_edit_quiz(request, course_id, quiz_id):
    """Quick edit quiz from Course Manager - redirects to course edit with quiz form"""
    course = get_object_or_404(Course, pk=course_id, instructor=request.user)
    quiz = get_object_or_404(LessonQuiz, pk=quiz_id, lesson__course=course)
    return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab=add assignment&edit_quiz={quiz_id}")


@instructor_required
def quick_edit_assignment(request, course_id, assignment_id):
    """Quick edit assignment from Course Manager - redirects to course edit with assignment form"""
    course = get_object_or_404(Course, pk=course_id, instructor=request.user)
    assignment = get_object_or_404(Assignment, pk=assignment_id, lesson__course=course)
    return redirect(reverse("instructor-course-edit", args=[course.id]) + f"?tab=add assignment&edit_assignment={assignment_id}")


@instructor_required
def student_results(request):
    """Instructors can review quizzes, assignments, and course progress per student"""
    courses = Course.objects.filter(instructor=request.user).order_by("-created_at")
    course_ids = list(courses.values_list("id", flat=True))
    course_map = {course.id: course for course in courses}

    course_filter_raw = request.GET.get("course_id")
    student_filter_raw = request.GET.get("student_id")
    search_query = request.GET.get("search", "").strip()
    active_tab = request.GET.get("tab", "summary")
    try:
        selected_course_id = int(course_filter_raw) if course_filter_raw else None
    except (TypeError, ValueError):
        selected_course_id = None
    try:
        selected_student_id = int(student_filter_raw) if student_filter_raw else None
    except (TypeError, ValueError):
        selected_student_id = None
    enrollments = Enrollment.objects.filter(course_id__in=course_ids).select_related("student", "course").order_by("-enrolled_at")
    student_ids = list({enrollment.student_id for enrollment in enrollments})

    lesson_totals = {}
    if course_ids:
        lesson_totals = {
            item["course_id"]: item["total"]
            for item in Lesson.objects.filter(course_id__in=course_ids)
            .values("course_id")
            .annotate(total=Count("id"))
        }

    progress_map = {}
    if student_ids and course_ids:
        progress_qs = LessonProgress.objects.filter(
            student_id__in=student_ids, lesson__course_id__in=course_ids
        ).select_related("lesson__course")
        for progress in progress_qs:
            key = (progress.student_id, progress.lesson.course_id)
            entry = progress_map.setdefault(key, {"completed": 0, "last_accessed": None})
            if progress.completed:
                entry["completed"] += 1
            if not entry["last_accessed"] or progress.last_accessed > entry["last_accessed"]:
                entry["last_accessed"] = progress.last_accessed

    lesson_quiz_scores = []
    platform_quiz_scores = []
    assignment_submissions_qs = AssignmentSubmission.objects.none()
    if student_ids and course_ids:
        lesson_quiz_scores = list(
            LessonQuizResponse.objects.filter(
                student_id__in=student_ids, quiz__lesson__course_id__in=course_ids
            )
            .values(
                "student_id",
                "quiz_id",
                "quiz__title",
                "quiz__lesson__course_id",
                "quiz__lesson__course__title",
            )
            .annotate(
                total_points=Sum("points_earned"),
                question_count=Count("question"),
                last_attempt=Max("submitted_at"),
            )
        )
        platform_quiz_scores = list(
            QuizResponse.objects.filter(
                student_id__in=student_ids, quiz__course_id__in=course_ids
            )
            .values(
                "student_id",
                "quiz_id",
                "quiz__title",
                "quiz__course__id",
                "quiz__course__title",
            )
            .annotate(
                total_points=Sum("points_earned"),
                question_count=Count("question"),
                last_attempt=Max("submitted_at"),
            )
        )
        assignment_submissions_qs = AssignmentSubmission.objects.filter(
            student_id__in=student_ids, assignment__lesson__course_id__in=course_ids
        ).select_related(
            "assignment",
            "assignment__lesson",
            "assignment__lesson__course",
        )

    total_assignments = assignment_submissions_qs.count()
    assignment_submissions = list(assignment_submissions_qs)
    total_quizzes = len(lesson_quiz_scores) + len(platform_quiz_scores)

    student_summary = {}

    def _ensure_student_entry(student):
        entry = student_summary.get(student.id)
        if entry:
            return entry
        entry = {
            "student": student,
            "courses": [],
            "quizzes": [],
            "assignments": [],
            "progress_total": 0,
            "course_count": 0,
        }
        student_summary[student.id] = entry
        return entry

    for enrollment in enrollments:
        student_entry = _ensure_student_entry(enrollment.student)
        key = (enrollment.student_id, enrollment.course_id)
        progress_info = progress_map.get(key, {})
        student_entry["courses"].append({
            "course": enrollment.course,
            "progress": enrollment.progress,
            "completed": enrollment.completed,
            "lessons_completed": progress_info.get("completed", 0),
            "total_lessons": lesson_totals.get(enrollment.course_id, 0),
            "last_accessed": progress_info.get("last_accessed"),
        })
        student_entry["progress_total"] += enrollment.progress
        student_entry["course_count"] += 1

    for quiz in lesson_quiz_scores:
        entry = student_summary.get(quiz["student_id"])
        if not entry:
            continue
        course_obj = course_map.get(quiz["quiz__lesson__course_id"])
        entry["quizzes"].append({
            "title": quiz["quiz__title"],
            "course_title": quiz.get("quiz__lesson__course__title") or (course_obj.title if course_obj else "Course"),
            "score": quiz["total_points"] or 0,
            "questions": quiz["question_count"],
            "last_attempt": quiz["last_attempt"],
            "type": "Lesson Quiz",
        })

    for quiz in platform_quiz_scores:
        entry = student_summary.get(quiz["student_id"])
        if not entry:
            continue
        course_obj = course_map.get(quiz["quiz__course__id"])
        entry["quizzes"].append({
            "title": quiz["quiz__title"],
            "course_title": quiz.get("quiz__course__title") or (course_obj.title if course_obj else "Course"),
            "score": quiz["total_points"] or 0,
            "questions": quiz["question_count"],
            "last_attempt": quiz["last_attempt"],
            "type": "Platform Quiz",
        })

    for submission in assignment_submissions:
        entry = student_summary.get(submission.student_id) or _ensure_student_entry(submission.student)
        course_title = submission.assignment.lesson.course.title if submission.assignment.lesson.course else "Course"
        entry["assignments"].append({
            "title": submission.assignment.title,
            "course_title": course_title,
            "score": submission.score,
            "max_score": submission.assignment.max_score,
            "submitted_at": submission.submitted_at,
            "feedback": submission.feedback,
            "status": "Reviewed" if submission.is_reviewed else "Pending Review",
        })

    for entry in student_summary.values():
        if entry["course_count"]:
            entry["progress_average"] = round(entry["progress_total"] / entry["course_count"], 1)
        else:
            entry["progress_average"] = 0
        entry["quizzes"].sort(key=lambda quiz: (-quiz["score"], quiz["title"]))

    all_entries = list(student_summary.values())
    filtered_entries = []
    search_lower = search_query.lower() if search_query else ""
    for entry in all_entries:
        if selected_student_id and entry["student"].id != selected_student_id:
            continue
        if selected_course_id:
            if not any(course_entry["course"].id == selected_course_id for course_entry in entry["courses"]):
                continue
        if search_lower:
            haystack = " ".join(
                filter(
                    None,
                    [
                        entry["student"].username,
                        entry["student"].get_full_name() or "",
                        entry["student"].email or "",
                    ],
                )
            ).lower()
            if search_lower not in haystack:
                continue
        filtered_entries.append(entry)

    student_rows = sorted(
        filtered_entries,
        key=lambda r: (-r["progress_average"], r["student"].username.lower()),
    )

    total_students = len(all_entries)
    total_progress = sum(entry["progress_total"] for entry in all_entries)
    progress_count = sum(entry["course_count"] for entry in all_entries)
    average_progress = round(total_progress / progress_count, 1) if progress_count else 0

    filtered_total_assignments = sum(len(entry["assignments"]) for entry in filtered_entries)
    filtered_total_quizzes = sum(len(entry["quizzes"]) for entry in filtered_entries)
    filtered_total_students = len(filtered_entries)
    filtered_course_count = sum(entry["course_count"] for entry in filtered_entries)
    filtered_total_progress = sum(entry["progress_total"] for entry in filtered_entries)
    filtered_average_progress = (
        round(filtered_total_progress / filtered_course_count, 1) if filtered_course_count else 0
    )
    filter_students = sorted(
        [entry["student"] for entry in all_entries],
        key=lambda user: user.username.lower(),
    )

    context = {
        "student_rows": student_rows,
        "course_count": len(course_ids),
        "total_students": total_students,
        "total_assignments": total_assignments,
        "total_quizzes": total_quizzes,
        "average_progress": average_progress,
        "has_courses": bool(course_ids),
        "filter_students": filter_students,
        "selected_course_id": selected_course_id,
        "selected_student_id": selected_student_id,
        "search_query": search_query,
        "active_tab": active_tab,
        "filtered_total_assignments": filtered_total_assignments,
        "filtered_total_quizzes": filtered_total_quizzes,
        "filtered_total_students": filtered_total_students,
        "filtered_average_progress": filtered_average_progress,
    }
    return render(request, "instructor/student-results.html", context)


@instructor_required
@require_POST
def download_student_reports(request):
    student_ids = request.POST.getlist("student_ids")
    if not student_ids:
        messages.warning(request, "Select at least one student to download reports.")
        return redirect(reverse("instructor-student-results"))

    students = CustomUser.objects.filter(id__in=student_ids, role="student")
    reports = []
    for student in students:
        if not Enrollment.objects.filter(
            student=student, course__instructor=request.user
        ).exists():
            continue
        filename, pdf_bytes = generate_progress_report_pdf(student, generated_by=request.user)
        reports.append((filename, pdf_bytes))

    if not reports:
        messages.warning(request, "No selected students are enrolled in your courses.")
        return redirect(reverse("instructor-student-results"))

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as zip_file:
        for filename, pdf_bytes in reports:
            zip_file.writestr(filename, pdf_bytes)
    buffer.seek(0)

    zip_name = f"student_reports_{datetime.now().strftime('%Y%m%d')}.zip"
    response = HttpResponse(buffer.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{zip_name}"'
    return response


@instructor_required
@require_POST
def send_student_reports(request):
    student_ids = request.POST.getlist("student_ids")
    if not student_ids:
        messages.warning(request, "Select at least one student before sending reports.")
        return redirect(reverse("instructor-student-results"))

    students = CustomUser.objects.filter(id__in=student_ids, role="student")
    sent_messages = 0
    for student in students:
        enrollment = Enrollment.objects.filter(
            student=student,
            course__instructor=request.user,
        ).select_related("course").first()
        if not enrollment:
            continue
        parent_links = StudentParentLink.objects.filter(student=student).select_related("parent")
        if not parent_links.exists():
            continue
        course = enrollment.course or Course.objects.filter(instructor=request.user).first()
        report_url = request.build_absolute_uri(
            reverse("export-progress-report-student", args=[student.id])
        )
        subject = f"{student.get_full_name() or student.username} Progress Summary"
        body = (
            f"Hello,\n\n"
            f"Here is the latest progress summary for {student.get_full_name() or student.username}. "
            f"You can download the full report here: {report_url}\n\n"
            f"Best regards,\n{request.user.get_full_name() or request.user.username}"
        )
        for link in parent_links:
            CourseMessage.objects.create(
                course=course,
                sender=request.user,
                recipient=link.parent,
                subject=subject,
                message=body,
            )
            sent_messages += 1

    if sent_messages:
        plural = "s" if sent_messages != 1 else ""
        messages.success(request, f"Sent {sent_messages} progress update{plural} to parents.")
    else:
        messages.warning(request, "No parents found for the selected students.")
    return redirect(reverse("instructor-student-results"))


def _add_quiz_questions(request, quiz, lesson_id):
    """Helper function to add quiz questions from form data"""
    # Get all question data from POST
    question_data = {}
    for key, value in request.POST.items():
        if key.startswith('question_type_'):
            q_index = key.replace('question_type_', '')
            if q_index not in question_data:
                question_data[q_index] = {}
            question_data[q_index]['type'] = value
        elif key.startswith('question_text_'):
            q_index = key.replace('question_text_', '')
            if q_index not in question_data:
                question_data[q_index] = {}
            question_data[q_index]['text'] = value
        elif key.startswith('question_points_'):
            q_index = key.replace('question_points_', '')
            if q_index not in question_data:
                question_data[q_index] = {}
            question_data[q_index]['points'] = int(value) if value else 1
        elif key.startswith('correct_answer_') and not key.startswith('correct_answer_input_'):
            q_index = key.replace('correct_answer_', '')
            if q_index not in question_data:
                question_data[q_index] = {}
            # Use the select value (A, B, C, or D)
            question_data[q_index]['correct_answer'] = value.strip().upper()
        elif key.startswith('correct_answer_input_'):
            # This is the hidden input - use it if select value is empty (for fill-in-blank)
            q_index = key.replace('correct_answer_input_', '')
            if q_index not in question_data:
                question_data[q_index] = {}
            # Only use this if we don't already have a correct_answer from the select
            if 'correct_answer' not in question_data[q_index] or not question_data[q_index]['correct_answer']:
                question_data[q_index]['correct_answer'] = value.strip()
        elif key.startswith('option_text_'):
            parts = key.split('_')
            if len(parts) >= 4:
                q_index = parts[2]
                opt_index = parts[3]
                if q_index not in question_data:
                    question_data[q_index] = {}
                if 'options' not in question_data[q_index]:
                    question_data[q_index]['options'] = {}
                if opt_index not in question_data[q_index]['options']:
                    question_data[q_index]['options'][opt_index] = {}
                question_data[q_index]['options'][opt_index]['text'] = value
        elif key.startswith('option_letter_'):
            parts = key.split('_')
            if len(parts) >= 4:
                q_index = parts[2]
                opt_index = parts[3]
                if q_index not in question_data:
                    question_data[q_index] = {}
                if 'options' not in question_data[q_index]:
                    question_data[q_index]['options'] = {}
                if opt_index not in question_data[q_index]['options']:
                    question_data[q_index]['options'][opt_index] = {}
                question_data[q_index]['options'][opt_index]['letter'] = value
    
    # Create questions
    order = 0
    for q_index, q_data in question_data.items():
        if not q_data.get('text') or not q_data.get('type'):
            continue
        
        question = LessonQuizQuestion.objects.create(
            quiz=quiz,
            question_text=q_data['text'],
            question_type=q_data['type'],
            correct_answer=q_data.get('correct_answer', ''),
            points=q_data.get('points', 1),
            order=order
        )
        
        # Add options for multiple choice questions
        if q_data['type'] == 'multiple_choice' and 'options' in q_data:
            opt_order = 0
            for opt_index, opt_data in sorted(q_data['options'].items()):
                if opt_data.get('text') and opt_data.get('letter'):
                    LessonQuizOption.objects.create(
                        question=question,
                        option_text=opt_data['text'],
                        option_letter=opt_data['letter'],
                        order=opt_order
                    )
                    opt_order += 1
        
        order += 1
