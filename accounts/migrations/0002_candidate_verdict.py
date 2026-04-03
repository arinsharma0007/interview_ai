from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="candidate",
            name="verdict",
            field=models.CharField(
                blank=True,
                choices=[("pass", "Pass"), ("fail", "Fail"), ("pending", "Pending")],
                default="pending",
                max_length=20,
            ),
        ),
    ]
