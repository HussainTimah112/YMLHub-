from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("courses", "0028_codechallenge_timer_required"),
    ]

    operations = [
        migrations.CreateModel(
            name="TokenizedCodeChallenge",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "title",
                    models.CharField(
                        default="Code Challenge",
                        help_text="Title shown to instructors when editing or previewing the challenge.",
                        max_length=255,
                    ),
                ),
                (
                    "code",
                    models.TextField(
                        help_text="Raw snippet that students will interact with.",
                    ),
                ),
                (
                    "points",
                    models.PositiveIntegerField(
                        default=1,
                        help_text="Points awarded when the student completes the challenge correctly.",
                    ),
                ),
                (
                    "max_attempts",
                    models.PositiveIntegerField(
                        default=3,
                        help_text="Maximum number of attempts a student can take.",
                    ),
                ),
                (
                    "blanks",
                    models.JSONField(
                        blank=True,
                        default=list,
                        help_text="Metadata for each blank (word_index, text, start, length, assigned).",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "lesson",
                    models.ForeignKey(
                        help_text="The lesson this challenge belongs to.",
                        on_delete=models.CASCADE,
                        related_name="tokenized_code_challenges",
                        to="courses.lesson",
                    ),
                ),
            ],
            options={
                "verbose_name": "Tokenized Code Challenge",
                "verbose_name_plural": "Tokenized Code Challenges",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="TokenizedCodeChallengeAttempt",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "attempt_number",
                    models.PositiveIntegerField(help_text="1-based attempt number for ordering"),
                ),
                (
                    "assigned_blanks",
                    models.JSONField(
                        default=list,
                        help_text="List of blank assignments submitted by the student.",
                    ),
                ),
                (
                    "score",
                    models.PositiveIntegerField(
                        default=0,
                        help_text="Points awarded for this attempt.",
                    ),
                ),
                (
                    "is_correct",
                    models.BooleanField(
                        default=False,
                        help_text="Whether every blank was filled with the expected value.",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "challenge",
                    models.ForeignKey(
                        on_delete=models.CASCADE,
                        related_name="type2_attempts",
                        to="courses.tokenizedcodechallenge",
                    ),
                ),
                (
                    "student",
                    models.ForeignKey(
                        on_delete=models.CASCADE,
                        related_name="tokenized_code_challenge_attempts",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Tokenized Code Challenge Attempt",
                "verbose_name_plural": "Tokenized Code Challenge Attempts",
                "ordering": ["-created_at"],
                "unique_together": {("student", "challenge", "attempt_number")},
            },
        ),
    ]

