from django.db import migrations


def add_upload_file_name_column(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import connect_db, ensure_column

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            ensure_column(
                cursor,
                "erp_amazon_product",
                "upload_file_name",
                "VARCHAR(255) NOT NULL DEFAULT ''",
            )
        connection.commit()
    finally:
        connection.close()


class Migration(migrations.Migration):
    dependencies = [("core", "0016_account_password_ciphertext")]

    operations = [
        migrations.RunPython(
            add_upload_file_name_column,
            migrations.RunPython.noop,
        )
    ]
