from django.db import migrations


def add_timestamp_defaults(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    schema_editor.execute(
        """
        ALTER TABLE erp_lingxing_ad_config
            MODIFY created_at DATETIME(6) NOT NULL
                DEFAULT CURRENT_TIMESTAMP(6),
            MODIFY updated_at DATETIME(6) NOT NULL
                DEFAULT CURRENT_TIMESTAMP(6)
                ON UPDATE CURRENT_TIMESTAMP(6)
        """
    )


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("core", "0018_lingxing_ad_config")]

    operations = [
        migrations.RunPython(
            add_timestamp_defaults,
            migrations.RunPython.noop,
        )
    ]
