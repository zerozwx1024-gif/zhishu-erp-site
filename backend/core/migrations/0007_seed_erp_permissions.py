from django.db import migrations


PERMISSIONS = {
    "organization.view": "查看组织",
    "organization.manage": "管理组织",
    "department.view": "查看部门",
    "department.manage": "管理部门",
    "user.view": "查看用户",
    "user.manage": "管理用户",
    "role.view": "查看角色",
    "role.manage": "管理角色",
    "account.view": "查看账号",
    "account.manage": "管理账号",
    "account.password_reset": "重置账号密码",
    "online.view": "查看在线表",
    "online.manage": "管理在线表",
    "online.ai_generate": "触发 AI Listing 生成",
    "prompt.manage": "管理 Prompt 配置",
    "audit.view": "查看审计日志",
}


def seed_permissions(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    content_type, _ = ContentType.objects.get_or_create(
        app_label="core",
        model="erpaccess",
    )
    for codename, name in PERMISSIONS.items():
        Permission.objects.get_or_create(
            content_type=content_type,
            codename=codename,
            defaults={"name": name},
        )


def unseed_permissions(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    Permission.objects.filter(
        content_type__app_label="core",
        content_type__model="erpaccess",
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("core", "0006_account_security_audit"),
    ]

    operations = [
        migrations.RunPython(seed_permissions, unseed_permissions),
    ]
