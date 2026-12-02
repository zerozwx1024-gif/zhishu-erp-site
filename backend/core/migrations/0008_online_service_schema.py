from django.db import migrations


def create_online_schema(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import init_db

    init_db(schema_editor.connection.settings_dict["NAME"])


class Migration(migrations.Migration):
    dependencies = [("core", "0007_seed_erp_permissions")]

    operations = [
        migrations.RunPython(
            create_online_schema,
            migrations.RunPython.noop,
        ),
    ]
