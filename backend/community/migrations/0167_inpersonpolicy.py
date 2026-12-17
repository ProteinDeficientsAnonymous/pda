from django.db import migrations, models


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
        ("community", "0166_eventrsvp_fund_covered"),
    ]

    operations = [
        migrations.CreateModel(
            name="InPersonPolicy",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("content", models.TextField(default="", max_length=50000)),
                ("content_pm", models.TextField(default="", max_length=50000)),
                ("content_html", models.TextField(default="", max_length=100000)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "In-person policy",
                "verbose_name_plural": "In-person policy",
            },
        ),
        migrations.RunPython(seed_policy, migrations.RunPython.noop),
    ]
