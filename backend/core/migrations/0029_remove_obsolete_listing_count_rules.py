from django.db import migrations


def remove_obsolete_listing_rules(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    from services.amazon.amazon_import_service import (
        persist_listing_length_prompt_rules,
    )

    persist_listing_length_prompt_rules(
        schema_editor.connection.settings_dict["NAME"]
    )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0028_four_stage_prompt_schema"),
    ]

    operations = [
        migrations.RunPython(
            remove_obsolete_listing_rules,
            migrations.RunPython.noop,
        )
    ]
