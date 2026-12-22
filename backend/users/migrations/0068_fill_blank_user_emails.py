from django.db import migrations, models


def fill_blank_emails(apps, schema_editor):
    User = apps.get_model("users", "User")
    blank = User.objects.filter(models.Q(email__isnull=True) | models.Q(email=""))
    for pk in blank.values_list("pk", flat=True):
        User.objects.filter(pk=pk).update(email=f"no-email-{pk}@example.invalid")


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0067_user_tentative_before_pause"),
    ]

    operations = [
        migrations.RunPython(fill_blank_emails, migrations.RunPython.noop),
    ]
