from django.db import migrations


def migrate_four_stage_prompt_schema(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import (
        persist_four_stage_prompt_schema,
    )

    persist_four_stage_prompt_schema(
        schema_editor.connection.settings_dict["NAME"]
    )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0027_ad_open_keywords"),
    ]

    operations = [
        migrations.RunPython(
            migrate_four_stage_prompt_schema,
            migrations.RunPython.noop,
        )
    ]
