from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_candidate_verdict"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="answer",
            options={"ordering": ["created_at"]},
        ),
        migrations.AlterField(
            model_name="candidate",
            name="duration_minutes",
            field=models.PositiveIntegerField(default=60),
        ),
        migrations.AlterUniqueTogether(
            name="answer",
            unique_together={("candidate", "question")},
        ),
    ]
