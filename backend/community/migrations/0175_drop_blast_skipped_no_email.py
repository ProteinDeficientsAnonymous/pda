from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("community", "0174_stop_using_blast_skipped_no_email"),
    ]

    # Re-add the field to state only so RemoveField can drop the column, SQLite included.
    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.SeparateDatabaseAndState(
                    state_operations=[
                        migrations.AddField(
                            model_name="eventemailblast",
                            name="skipped_no_email_count",
                            field=models.PositiveIntegerField(default=0, db_default=0),
                        ),
                    ],
                ),
                migrations.RemoveField(model_name="eventemailblast", name="skipped_no_email_count"),
            ],
        ),
    ]
