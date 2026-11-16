from django.db import migrations


FEEDBACK_TIME_COLUMNS = (
    "sp_auto_fixed_feedback_time",
    "sp_auto_pick_feedback_time",
    "sp_manual_asin_feedback_time",
    "sp_manual_keyword_feedback_time",
    "sb_video_feedback_time",
    "sd_asin_feedback_time",
    "sd_audience_feedback_time",
)


def add_ad_open_feedback_time_columns(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import connect_db, ensure_column

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            for column_name in FEEDBACK_TIME_COLUMNS:
                ensure_column(
                    cursor,
                    "erp_amazon_product",
                    column_name,
                    "DATETIME(6) NULL",
                )
        connection.commit()
    finally:
        connection.close()


class Migration(migrations.Migration):
    dependencies = [("core", "0020_ad_open_feedback")]

    operations = [
        migrations.RunPython(
            add_ad_open_feedback_time_columns,
            migrations.RunPython.noop,
        )
    ]
