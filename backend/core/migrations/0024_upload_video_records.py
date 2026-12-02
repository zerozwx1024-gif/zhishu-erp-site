from django.db import migrations


VIDEO_RECORD_COLUMNS = (
    (
        "upload_video_result",
        "VARCHAR(50) NOT NULL DEFAULT '未上传'",
    ),
    (
        "upload_video_file_name",
        "VARCHAR(255) NOT NULL DEFAULT ''",
    ),
    ("upload_video_time", "DATETIME(6) NULL"),
)


def add_upload_video_record_columns(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import connect_db, ensure_column

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            for column_name, definition in VIDEO_RECORD_COLUMNS:
                ensure_column(
                    cursor,
                    "erp_amazon_product",
                    column_name,
                    definition,
                )
        connection.commit()
    finally:
        connection.close()


class Migration(migrations.Migration):
    dependencies = [("core", "0023_upload_video_m3u8")]

    operations = [
        migrations.RunPython(
            add_upload_video_record_columns,
            migrations.RunPython.noop,
        )
    ]
