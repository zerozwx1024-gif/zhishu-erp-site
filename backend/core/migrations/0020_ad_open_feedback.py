from django.db import migrations


AD_OPEN_COLUMNS = (
    ("ad_open_feedback", "VARCHAR(1000) NOT NULL DEFAULT ''"),
    ("ad_open_feedback_time", "DATETIME(6) NULL"),
    ("sp_auto_fixed_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
    ("sp_auto_pick_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
    ("sp_manual_asin_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
    ("sp_manual_keyword_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
    ("sb_video_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
    ("sd_asin_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
    ("sd_audience_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
)


def add_ad_open_feedback_columns(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import connect_db, ensure_column

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            for column_name, definition in AD_OPEN_COLUMNS:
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
    dependencies = [("core", "0019_lingxing_ad_config_timestamp_defaults")]

    operations = [
        migrations.RunPython(
            add_ad_open_feedback_columns,
            migrations.RunPython.noop,
        )
    ]
