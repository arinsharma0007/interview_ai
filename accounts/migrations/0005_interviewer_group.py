from django.conf import settings
from django.db import migrations


def create_interviewer_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    database = schema_editor.connection.alias
    group, _ = Group.objects.using(database).get_or_create(name="Interviewers")
    group.user_set.set(User.objects.using(database).all())


def remove_interviewer_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.using(schema_editor.connection.alias).filter(name="Interviewers").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0004_candidate_interview_token"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(create_interviewer_group, remove_interviewer_group),
    ]
