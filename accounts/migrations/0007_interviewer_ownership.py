from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def assign_existing_records(apps, schema_editor):
    database = schema_editor.connection.alias
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    Candidate = apps.get_model("accounts", "Candidate")
    Question = apps.get_model("accounts", "Question")

    # Before ownership existed, all workspace records were shared. Keep them
    # together under the first account so they remain available after isolation.
    first_user = User.objects.using(database).order_by("pk").first()
    if first_user:
        Candidate.objects.using(database).filter(owner__isnull=True).update(owner_id=first_user.pk)
        Question.objects.using(database).filter(owner__isnull=True).update(owner_id=first_user.pk)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_candidate_interview_submitted_at"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="candidate",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="interview_candidates",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="question",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="interview_questions",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(assign_existing_records, migrations.RunPython.noop),
    ]
