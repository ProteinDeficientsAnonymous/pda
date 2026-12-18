from django.db import migrations

from community.speech.seed import seed_club_template


def _seed(apps, _schema_editor):
    seed_club_template(apps.get_model("community", "SpeechTemplate"))


class Migration(migrations.Migration):
    dependencies = [
        ("community", "0169_speechtemplate_club_pm"),
    ]

    operations = [
        migrations.RunPython(_seed, migrations.RunPython.noop),
    ]
