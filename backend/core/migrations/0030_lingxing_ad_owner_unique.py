from django.db import migrations


OLD_INDEX = "uq_lingxing_ad_store_type"
NEW_INDEX = "uq_lingxing_ad_owner_store_type"
TABLE = "erp_lingxing_ad_config"


def _index_exists(cursor, index_name):
    cursor.execute(
        """
        SELECT COUNT(*) AS count
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA=DATABASE()
          AND TABLE_NAME=%s
          AND INDEX_NAME=%s
        """,
        (TABLE, index_name),
    )
    row = cursor.fetchone()
    return bool(row and int(row[0] or 0))


def use_owner_scoped_unique_key(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    with schema_editor.connection.cursor() as cursor:
        if _index_exists(cursor, OLD_INDEX):
            cursor.execute(
                f"ALTER TABLE `{TABLE}` DROP INDEX `{OLD_INDEX}`"
            )
        if not _index_exists(cursor, NEW_INDEX):
            cursor.execute(
                f"""
                ALTER TABLE `{TABLE}`
                ADD UNIQUE KEY `{NEW_INDEX}`
                    (`owner_name`, `store_id`, `campaign_type`)
                """
            )


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("core", "0029_remove_obsolete_listing_count_rules"),
    ]

    operations = [
        migrations.RunPython(
            use_owner_scoped_unique_key,
            migrations.RunPython.noop,
        )
    ]
