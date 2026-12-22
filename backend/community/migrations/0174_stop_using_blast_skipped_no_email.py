from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("community", "0173_speech_restaurant_notes_blank"),
    ]

    # The column stays, with a DB default for inserts that omit it, until 0175 drops it.
    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name="eventemailblast", name="skipped_no_email_count"),
            ],
            database_operations=[
                migrations.AlterField(
                    model_name="eventemailblast",
                    name="skipped_no_email_count",
                    field=models.PositiveIntegerField(default=0, db_default=0),
                ),
            ],
        ),
    ]
