from django.db import migrations


def update_listing_prompt_limits(apps, schema_editor):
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
        (
            "core",
            "0013_auditlog_source_event_id_auditoutboxevent_and_more",
        )
    ]

    operations = [
        migrations.RunPython(
            update_listing_prompt_limits,
            migrations.RunPython.noop,
        )
    ]
