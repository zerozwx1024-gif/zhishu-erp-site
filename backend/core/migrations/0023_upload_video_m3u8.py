from django.db import migrations


PRODUCT_COLUMNS = (
    ("m3u8_url", "VARCHAR(1000) NOT NULL DEFAULT ''"),
    ("upload_video", "VARCHAR(10) NOT NULL DEFAULT '关'"),
)


def add_upload_video_columns(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import connect_db, ensure_column

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            for column_name, definition in PRODUCT_COLUMNS:
                ensure_column(
                    cursor,
                    "erp_amazon_product",
                    column_name,
                    definition,
                )
            ensure_column(
                cursor,
                "erp_amazon_listing_cache",
                "m3u8_url",
                "VARCHAR(1000) NOT NULL DEFAULT ''",
            )
        connection.commit()
    finally:
        connection.close()


class Migration(migrations.Migration):
    dependencies = [("core", "0022_rpa_feedback_snapshots")]

    operations = [
        migrations.RunPython(
            add_upload_video_columns,
            migrations.RunPython.noop,
        )
    ]
