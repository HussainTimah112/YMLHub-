from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("courses", "0029_tokenized_code_challenge"),
    ]

    operations = [
        migrations.AddField(
            model_name="tokenizedcodechallenge",
            name="max_attempts",
            field=models.PositiveIntegerField(
                default=3,
                help_text="Maximum number of attempts a student can take for this challenge.",
            ),
        ),
        migrations.CreateModel(
            name="TokenizedCodeChallengeAttempt",
            fields=[
                (
                    "id",
                    models.BigAutoField(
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

