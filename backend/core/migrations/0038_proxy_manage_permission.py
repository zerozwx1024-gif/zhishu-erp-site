from django.db import migrations


def seed_proxy_manage_permission(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    Role = apps.get_model("core", "Role")
    content_type, _ = ContentType.objects.get_or_create(
        app_label="core",
        model="erpaccess",
    )
    permission, _ = Permission.objects.get_or_create(
        content_type=content_type,
        codename="proxy.manage",
        defaults={"name": "管理代理配置"},
    )
    for role in Role.objects.filter(permissions__codename="prompt.manage").distinct():
        role.permissions.add(permission)


class Migration(migrations.Migration):
    dependencies = [("core", "0037_account_failed_login_window")]

    operations = [
        migrations.RunPython(
            seed_proxy_manage_permission,
            migrations.RunPython.noop,
        )
    ]
