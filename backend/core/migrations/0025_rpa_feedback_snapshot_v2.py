from django.db import migrations


def create_feedback_snapshot_v2(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import (
        ensure_rpa_feedback_snapshot_table,
    )

    with schema_editor.connection.cursor() as cursor:
        ensure_rpa_feedback_snapshot_table(cursor)
        cursor.execute("DROP TABLE IF EXISTS erp_rpa_feedback_snapshot")


class Migration(migrations.Migration):
    dependencies = [("core", "0024_upload_video_records")]

    operations = [
        migrations.RunPython(
            create_feedback_snapshot_v2,
            migrations.RunPython.noop,
        ),
    ]
