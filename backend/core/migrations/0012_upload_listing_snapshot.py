from django.db import migrations


def add_upload_listing_column(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import connect_db, ensure_column

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            ensure_column(
                cursor,
                "erp_amazon_product",
                "upload_listing_json",
                "LONGTEXT NULL",
            )
        connection.commit()
    finally:
        connection.close()


class Migration(migrations.Migration):
    dependencies = [("core", "0011_granular_permissions")]

    operations = [
        migrations.RunPython(
            add_upload_listing_column,
            migrations.RunPython.noop,
        )
    ]
