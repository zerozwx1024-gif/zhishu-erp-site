from django.db import migrations


def restore_listing_bullet_emoji_rules(apps, schema_editor):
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
        ("core", "0014_listing_prompt_character_limits"),
    ]

    operations = [
        migrations.RunPython(
            restore_listing_bullet_emoji_rules,
            migrations.RunPython.noop,
        )
    ]
