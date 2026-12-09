import uuid

from django.db import migrations, models


def populate_interview_tokens(apps, schema_editor):
    Candidate = apps.get_model("accounts", "Candidate")
    database = schema_editor.connection.alias
    for candidate in Candidate.objects.using(database).filter(interview_token__isnull=True).iterator():
        candidate.interview_token = uuid.uuid4()
        candidate.save(using=database, update_fields=["interview_token"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_candidate_resume"),
    ]

    operations = [
        migrations.AddField(
            model_name="candidate",
            name="interview_token",
            field=models.UUIDField(null=True, unique=True, editable=False),
        ),
        migrations.RunPython(populate_interview_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="candidate",
            name="interview_token",
            field=models.UUIDField(default=uuid.uuid4, unique=True, editable=False),
        ),
    ]
