from django.db import migrations


def seed_account_reveal_permission(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    Role = apps.get_model("core", "Role")
    content_type, _ = ContentType.objects.get_or_create(
        app_label="core",
        model="erpaccess",
    )
    permission, _ = Permission.objects.get_or_create(
        content_type=content_type,
        codename="account.reveal_password",
        defaults={"name": "查看账号明文密码"},
    )
    for role in Role.objects.filter(
        permissions__codename="account.update",
    ).distinct():
        role.permissions.add(permission)


class Migration(migrations.Migration):
    dependencies = [("core", "0031_component_permissions")]

    operations = [
        migrations.RunPython(
            seed_account_reveal_permission,
            migrations.RunPython.noop,
        ),
    ]
