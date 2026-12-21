from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0065_lowercase_user_emails_ci_unique"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="attendance_policy_consent_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
