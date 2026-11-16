from django.db import migrations


def create_rpa_feedback_snapshot_table(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import (
        connect_db,
        ensure_rpa_feedback_snapshot_table,
    )

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            ensure_rpa_feedback_snapshot_table(cursor)
        connection.commit()
    finally:
        connection.close()


class Migration(migrations.Migration):
    dependencies = [("core", "0021_ad_open_feedback_times")]

    operations = [
        migrations.RunPython(
            create_rpa_feedback_snapshot_table,
            migrations.RunPython.noop,
        )
    ]
