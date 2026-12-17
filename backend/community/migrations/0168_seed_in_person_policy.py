from django.db import migrations


def seed_policy(apps, schema_editor):
    from community.content.in_person_policy_default import (
        IN_PERSON_POLICY_PM,
        in_person_policy_html,
    )

    InPersonPolicy = apps.get_model("community", "InPersonPolicy")
    InPersonPolicy.objects.update_or_create(
        pk=1,
        defaults={"content_pm": IN_PERSON_POLICY_PM, "content_html": in_person_policy_html()},
    )


class Migration(migrations.Migration):
    dependencies = [
        ("community", "0167_inpersonpolicy"),
    ]

    operations = [migrations.RunPython(seed_policy, migrations.RunPython.noop)]
