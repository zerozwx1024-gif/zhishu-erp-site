from django.db import migrations


def create_lingxing_ad_config_table(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    schema_editor.execute(
        """
        CREATE TABLE IF NOT EXISTS erp_lingxing_ad_config (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            owner_name VARCHAR(100) NOT NULL DEFAULT '',
            store_name VARCHAR(100) NOT NULL,
            store_id VARCHAR(64) NOT NULL,
            campaign_type VARCHAR(100) NOT NULL DEFAULT '',
            campaign_id VARCHAR(64) NOT NULL DEFAULT '',
            created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
            updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                ON UPDATE CURRENT_TIMESTAMP(6),
            UNIQUE KEY uq_lingxing_ad_store_type (store_id, campaign_type),
            KEY idx_lingxing_ad_store_name (store_name)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
    )


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("core", "0017_amazon_product_upload_file_name")]

    operations = [
        migrations.RunPython(
            create_lingxing_ad_config_table,
            migrations.RunPython.noop,
        )
    ]
