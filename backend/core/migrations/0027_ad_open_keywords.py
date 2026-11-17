from django.db import migrations


def add_ad_open_keywords_column(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import connect_db, ensure_column

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            ensure_column(
                cursor,
                "erp_amazon_product",
                "ad_open_keywords_json",
                "LONGTEXT NULL",
            )
        connection.commit()
    finally:
        connection.close()


class Migration(migrations.Migration):
    dependencies = [("core", "0026_rpa_feedback_snapshot_v3")]

    operations = [
        migrations.RunPython(
            add_ad_open_keywords_column,
            migrations.RunPython.noop,
        )
    ]
