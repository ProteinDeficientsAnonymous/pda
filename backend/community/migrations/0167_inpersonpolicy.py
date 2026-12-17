from django.db import migrations, models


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
    ]
