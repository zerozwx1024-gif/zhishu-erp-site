from django.db import migrations


def add_ai_requester_columns(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import connect_db, ensure_column

    connection = connect_db(schema_editor.connection.settings_dict["NAME"])
    try:
        with connection.cursor() as cursor:
            ensure_column(
                cursor,
                "erp_amazon_product",
                "ai_listing_requested_by_id",
                "BIGINT NULL",
            )
            ensure_column(
                cursor,
                "erp_amazon_product",
                "ai_listing_requested_by_name",
                "VARCHAR(100) NOT NULL DEFAULT ''",
            )
            ensure_column(
                cursor,
                "erp_amazon_listing_generation",
                "requested_by_id",
                "BIGINT NULL",
            )
            ensure_column(
                cursor,
                "erp_amazon_listing_generation",
                "requested_by_name",
                "VARCHAR(100) NOT NULL DEFAULT ''",
            )
        connection.commit()
    finally:
        connection.close()


class Migration(migrations.Migration):
    dependencies = [("core", "0008_online_service_schema")]

    operations = [
        migrations.RunPython(
            add_ai_requester_columns,
            migrations.RunPython.noop,
        )
    ]
