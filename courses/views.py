import json
import random
from datetime import datetime

from django.core import signing
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from users.decorators import instructor_required

from .models import (
    CodeChallenge,
    CodeChallengeAttempt,
    Enrollment,
    TokenizedCodeChallenge,
    TokenizedCodeChallengeAttempt,
)
from .signals import create_code_challenge_completion_notification


def _get_ordered_phrase_ids(challenge: CodeChallenge) -> list[int]:
    return [phrase.id for phrase in challenge.phrases.all().order_by("order")]


def _build_phrase_groups(challenge: CodeChallenge) -> list[dict]:
    groups = []
    current_key = None
    for phrase in challenge.phrases.all().order_by("order", "id"):
        group_key = (phrase.or_group or "").strip()
        if group_key:
            if groups and current_key == group_key and groups[-1]["type"] == "or":
                groups[-1]["ids"].append(phrase.id)
            else:
                groups.append({"type": "or", "key": group_key, "ids": [phrase.id]})
            current_key = group_key
        else:
            groups.append({"type": "single", "key": phrase.id, "ids": [phrase.id]})
            current_key = None
    return groups


def _evaluate_phrase_order(filtered_order: list[int], phrase_groups: list[dict]) -> tuple[int, bool]:
    pointer = 0
    correct_positions = 0
    all_groups_matched = True
    for group in phrase_groups:
        group_len = len(group["ids"])
        chunk = filtered_order[pointer : pointer + group_len]
        if not chunk:
            all_groups_matched = False
            break
        if group["type"] == "single":
            if chunk[0] == group["ids"][0]:
                correct_positions += 1
            else:
                all_groups_matched = False
        else:
            if len(chunk) == group_len and set(chunk) == set(group["ids"]):
                correct_positions += group_len
            else:
                all_groups_matched = False
        pointer += len(chunk)
    return correct_positions, all_groups_matched


def _challenge_phrase_order_session_key(challenge_id: int) -> str:
    return f"code_challenge_order_{challenge_id}"


def _get_persistent_display_phrases(request, challenge: CodeChallenge) -> list[CodeChallenge]:
    phrases = list(challenge.phrases.all())
    if not phrases:
        request.session.pop(_challenge_phrase_order_session_key(challenge.id), None)
        return []

    session_key = _challenge_phrase_order_session_key(challenge.id)
    stored_order = request.session.get(session_key)
    phrase_ids = [phrase.id for phrase in phrases]

    order_is_valid = (
        isinstance(stored_order, list)
        and len(stored_order) == len(phrase_ids)
        and set(stored_order) == set(phrase_ids)
    )

    if order_is_valid:
        order = stored_order
    else:
        order = phrase_ids.copy()
        random.shuffle(order)
        request.session[session_key] = order
        request.session.modified = True

    phrase_map = {phrase.id: phrase for phrase in phrases}
    return [phrase_map[phrase_id] for phrase_id in order if phrase_id in phrase_map]


@login_required
def code_challenge_attempt(request, challenge_id):
    challenge = get_object_or_404(CodeChallenge.objects.prefetch_related("phrases"), id=challenge_id)
    user = request.user

    if not user.is_student():
        messages.error(request, "Only students can attempt code challenges.")
        return redirect("dashboard")

    if not challenge.is_active:
        messages.error(request, "This code challenge is currently inactive.")
        return redirect("my-courses")

    if not Enrollment.objects.filter(student=user, course=challenge.course).exists():
        messages.error(request, "You must be enrolled in the course to attempt this challenge.")
        return redirect("my-courses")

    ordered_phrase_ids = _get_ordered_phrase_ids(challenge)
    phrase_groups = _build_phrase_groups(challenge)
    if not ordered_phrase_ids:
        messages.error(request, "This challenge has no phrases configured yet.")
        return redirect("my-courses")

    attempts_qs = challenge.attempts.filter(student=user).order_by("attempt_number")
    attempts_count = attempts_qs.count()
    solved_attempt = attempts_qs.filter(is_correct=True).order_by("-attempt_number").first()
    has_solved = solved_attempt is not None
    attempts_left = 0 if has_solved else max(0, challenge.max_attempts - attempts_count)
    timer_signer = signing.Signer()
    start_requested = request.GET.get("start") == "1"
    timer_active = bool(challenge.timer_required and challenge.timer_minutes and start_requested)
    challenge_timer_start = None
    challenge_timer_token = None
    if timer_active:
        challenge_timer_start = timezone.now()
        challenge_timer_token = timer_signer.sign(f"{challenge.id}:{challenge_timer_start.timestamp()}")

    start_query = request.GET.copy()
    start_query.pop("start", None)
    start_query["start"] = "1"
    start_url = f"?{start_query.urlencode()}"

    if request.method == "POST":
        if has_solved:
            messages.info(request, "You've already solved this challenge; review your score below.")
            return redirect(reverse("code-challenge-attempt", args=[challenge.id]))

        if attempts_left <= 0:
            messages.error(request, "You have reached the maximum number of attempts for this challenge.")
            return redirect(reverse("code-challenge-attempt", args=[challenge.id]))

        if challenge.timer_required and challenge.timer_minutes:
            raw_timer_token = request.POST.get("challenge_timer_token", "")
            if not raw_timer_token:
                messages.error(
                    request,
                    "Start the challenge to begin the timer before submitting."
                )
                return redirect(
                    reverse("code-challenge-attempt", args=[challenge.id]) + start_url
                )
            try:
                signed = timer_signer.unsign(raw_timer_token)
                challenge_id_str, timestamp_str = signed.split(":")
                if int(challenge_id_str) != challenge.id:
                    raise ValueError("challenge mismatch")
                start_timestamp = float(timestamp_str)
            except (signing.BadSignature, ValueError, IndexError):
                messages.error(request, "Invalid challenge timer token. Please refresh and try again.")
                return redirect(reverse("code-challenge-attempt", args=[challenge.id]))
            started_at = timezone.make_aware(datetime.fromtimestamp(start_timestamp), timezone.get_current_timezone())
            deadline = started_at + timezone.timedelta(minutes=challenge.timer_minutes)
            if timezone.now() > deadline:
                messages.error(request, "The timer for this challenge has expired.")
                return redirect(reverse("code-challenge-attempt", args=[challenge.id]))

        raw_order = request.POST.get("ordered_phrases", "[]")
        try:
            submitted_order = json.loads(raw_order)
        except json.JSONDecodeError:
            submitted_order = []

        filtered_order = []
        seen = set()
        for phrase_id in submitted_order:
            if phrase_id in ordered_phrase_ids and phrase_id not in seen:
                filtered_order.append(phrase_id)
                seen.add(phrase_id)
            if len(filtered_order) == len(ordered_phrase_ids):
                break

        total_phrases = len(ordered_phrase_ids)
        correct_positions, all_groups_matched = _evaluate_phrase_order(filtered_order, phrase_groups)

        score = 0
        if total_phrases:
            score = round((correct_positions / total_phrases) * challenge.points)

        is_correct = all_groups_matched and len(filtered_order) == total_phrases
        attempt_number = attempts_count + 1

        attempt = CodeChallengeAttempt.objects.create(
            student=user,
            challenge=challenge,
            attempt_number=attempt_number,
            submitted_order=filtered_order,
            score=score,
            is_correct=is_correct,
        )

        if is_correct:
            create_code_challenge_completion_notification(challenge, user, score, attempt.id)
            messages.success(
                request,
                f"Perfect order! You earned {score} points for completing '{challenge.title}'.",
            )
        else:
            remaining = max(0, challenge.max_attempts - attempt_number)
            messages.warning(
                request,
                f"{correct_positions}/{total_phrases} phrases are in the right slot. "
                f"Attempts left: {remaining}.",
            )

        return redirect(reverse("code-challenge-attempt", args=[challenge.id]))

    display_phrases = []
    order_session_key = _challenge_phrase_order_session_key(challenge.id)
    if has_solved:
        request.session.pop(order_session_key, None)
    else:
        display_phrases = _get_persistent_display_phrases(request, challenge)

    show_correct_answer = not has_solved and attempts_left <= 0
    context = {
        "challenge": challenge,
        "course": challenge.course,
        "lesson": challenge.lesson if challenge.lesson else None,
        "display_phrases": display_phrases,
        "attempts": attempts_qs,
        "attempts_left": attempts_left,
        "max_attempts": challenge.max_attempts,
        "total_phrases": len(ordered_phrase_ids),
        "preview_mode": False,
        "show_answers": False,
        "ordered_phrase_ids": ordered_phrase_ids,
        "recent_attempt": attempts_qs.order_by("-attempt_number").first(),
        "challenge_solved": has_solved,
        "solved_attempt": solved_attempt,
        "challenge_timer_minutes": challenge.timer_minutes if timer_active else 0,
        "challenge_timer_token": challenge_timer_token,
        "challenge_timer_start_unix": int(challenge_timer_start.timestamp()) if challenge_timer_start else None,
        "challenge_timer_required": challenge.timer_required,
        "challenge_timer_active": timer_active,
        "challenge_start_url": start_url,
        "show_correct_answer": show_correct_answer,
        "correct_answer_phrases": list(challenge.phrases.all().order_by("order")),
        "correct_answer_message": "this is the correct answer good luck next time !",
    }
    return render(request, "base/code-challenge-attempt.html", context)


@instructor_required
def code_challenge_preview(request, challenge_id):
    challenge = get_object_or_404(CodeChallenge.objects.prefetch_related("phrases"), id=challenge_id)
    user = request.user
    course = challenge.course

    instructor_matches = course.instructor_id == user.id if course.instructor else False
    if not (instructor_matches or user.is_staff or user.is_superuser or user.role == 'admin'):
        messages.error(request, "You don't have permission to preview this challenge.")
        return redirect(reverse("instructor-course-edit", args=[course.id]) + "?tab=challenges type 1")

    ordered_phrase_ids = _get_ordered_phrase_ids(challenge)
    display_phrases = list(challenge.phrases.all())
    random.shuffle(display_phrases)

    context = {
        "challenge": challenge,
        "course": course,
        "display_phrases": display_phrases,
        "preview_mode": True,
        "show_answers": True,
        "ordered_phrase_ids": ordered_phrase_ids,
        "attempts": challenge.attempts.order_by("-attempt_number")[:5],
        "attempts_left": challenge.max_attempts,
        "max_attempts": challenge.max_attempts,
        "total_phrases": len(ordered_phrase_ids),
        "recent_attempt": None,
    }
    return render(request, "base/code-challenge-attempt.html", context)


@login_required
def tokenized_code_challenge_attempt(request, challenge_id):
    challenge = get_object_or_404(
        TokenizedCodeChallenge.objects.select_related("lesson__course", "lesson__course__instructor"),
        id=challenge_id,
    )
    user = request.user

    if not user.is_student():
        messages.error(request, "Only students can attempt code challenges.")
        return redirect("dashboard")

    course = challenge.lesson.course
    if not Enrollment.objects.filter(student=user, course=course).exists():
        messages.error(request, "You must be enrolled in the course to attempt this challenge.")
        return redirect("my-courses")

    attempts_qs = TokenizedCodeChallengeAttempt.objects.filter(student=user, challenge=challenge).order_by("attempt_number")
    attempts_count = attempts_qs.count()
    has_solved = attempts_qs.filter(is_correct=True).exists()
    attempts_left = 0 if has_solved else max(0, challenge.max_attempts - attempts_count)
    latest_attempt = attempts_qs.order_by("-attempt_number").first()

    if request.method == "POST":
        if has_solved:
            messages.info(request, "You've already solved this challenge; review your score below.")
            return redirect(reverse("tokenized-code-challenge-attempt", args=[challenge.id]))

        if attempts_left <= 0:
            messages.error(request, "You have reached the maximum number of attempts for this challenge.")
            return redirect(reverse("tokenized-code-challenge-attempt", args=[challenge.id]))

        raw_blanks = request.POST.get("code_challenge_blanks", "[]")
        try:
            submitted_blanks = json.loads(raw_blanks)
        except json.JSONDecodeError:
            submitted_blanks = []

        # Use token_index as primary key, fallback to (word_index, start) for compatibility
        blank_lookup_by_token = {}
        blank_lookup_by_position = {}
        for blank in challenge.blanks:
            token_index = blank.get("token_index")
            word_index = blank.get("word_index")
            start = blank.get("start")
            if token_index is not None:
                blank_lookup_by_token[int(token_index)] = blank
            if word_index is not None and start is not None:
                key = (int(word_index), int(start))
                blank_lookup_by_position[key] = blank

        sanitized_blanks = []
        for entry in submitted_blanks:
            if not isinstance(entry, dict):
                continue
            token_index = entry.get("token_index")
            word_index = entry.get("word_index")
            start = entry.get("start")
            
            blank_source = None
            # Try to match by token_index first (preferred)
            if token_index is not None:
                try:
                    token_idx = int(token_index)
                    if token_idx in blank_lookup_by_token:
                        blank_source = blank_lookup_by_token[token_idx]
                except (TypeError, ValueError):
                    pass
            
            # Fallback to position-based matching
            if blank_source is None and word_index is not None and start is not None:
                try:
                    key = (int(word_index), int(start))
                    if key in blank_lookup_by_position:
                        blank_source = blank_lookup_by_position[key]
                except (TypeError, ValueError):
                    pass
            
            if blank_source is None:
                continue
                
            sanitized_blanks.append(
                {
                    "token_index": token_index if token_index is not None else blank_source.get("token_index"),
                    "word_index": word_index if word_index is not None else blank_source.get("word_index"),
                    "text": blank_source.get("text", "").strip(),
                    "start": start if start is not None else blank_source.get("start"),
                    "length": entry.get("length") or blank_source.get("length"),
                    "assigned": (entry.get("assigned") or "").strip(),
                }
            )

        if not sanitized_blanks:
            messages.error(request, "No blanks were submitted for this challenge.")
            return redirect(reverse("tokenized-code-challenge-attempt", args=[challenge.id]))

        is_correct = all(
            blank["assigned"] == blank["text"] and blank["text"]
            for blank in sanitized_blanks
        )

        attempt_number = attempts_count + 1
        score = challenge.points if is_correct else 0

        TokenizedCodeChallengeAttempt.objects.create(
            student=user,
            challenge=challenge,
            attempt_number=attempt_number,
            assigned_blanks=sanitized_blanks,
            score=score,
            is_correct=is_correct,
        )

        if is_correct:
            messages.success(request, f"Perfect! You earned {score} points for completing '{challenge.title}'.")
        else:
            remaining = max(0, challenge.max_attempts - attempt_number)
            messages.warning(
                request,
                f"Some answers are incorrect. Attempts left: {remaining}. Keep trying.",
            )

        return redirect(reverse("tokenized-code-challenge-attempt", args=[challenge.id]))

    # Debug: Log challenge data for troubleshooting
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"Loading challenge {challenge.id}: {len(challenge.blanks)} blanks, code length: {len(challenge.code)}")
    logger.info(f"Blanks token_index values: {[b.get('token_index') for b in challenge.blanks]}")
    logger.info(f"Code first 100 chars: {repr(challenge.code[:100])}")
    
    # Show solution when all attempts are exhausted and not solved
    show_solution = attempts_left == 0 and not has_solved
    
    context = {
        "challenge": challenge,
        "course": course,
        "lesson": challenge.lesson,
        "attempts_left": attempts_left,
        "max_attempts": challenge.max_attempts,
        "attempts_count": attempts_count,
        "latest_attempt": latest_attempt,
        "show_solution": show_solution,
        "has_solved": has_solved,
    }
    return render(request, "base/tokenized-code-challenge-attempt.html", context)

