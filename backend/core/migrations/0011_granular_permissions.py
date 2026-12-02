from django.db import migrations


NEW_PERMISSIONS = {
    "organization.create": "新建组织",
    "organization.update": "修改组织",
    "organization.delete": "删除组织",
    "department.create": "新建部门",
    "department.update": "修改部门",
    "department.delete": "删除部门",
    "user.create": "新建用户",
    "user.update": "修改用户",
    "user.delete": "删除用户",
    "user.field.contact": "查看用户联系方式",
    "role.create": "新建角色",
    "role.update": "修改角色",
    "role.delete": "删除角色",
    "account.create": "新建账号",
    "account.update": "修改账号",
    "account.delete": "删除账号",
    "account.field.contact": "查看账号联系方式",
    "account.field.last_login_ip": "查看最后登录 IP",
    "online.import": "导入在线表数据",
    "online.update": "修改在线表业务数据",
    "online.field.sample": "查看竞品样本列",
    "online.field.prompt": "查看 Prompt 数据列",
    "online.field.listing": "查看 Listing 结果列",
}

LEGACY_ACTIONS = {
    "organization.manage": (
        "organization.create",
        "organization.update",
        "organization.delete",
        "organization.view",
    ),
    "department.manage": (
        "department.create",
        "department.update",
        "department.delete",
        "department.view",
    ),
    "user.manage": (
        "user.create",
        "user.update",
        "user.delete",
        "user.view",
    ),
    "role.manage": (
        "role.create",
        "role.update",
        "role.delete",
        "role.view",
    ),
    "account.manage": (
        "account.create",
        "account.update",
        "account.delete",
        "account.view",
    ),
    "online.manage": (
        "online.import",
        "online.update",
        "online.view",
    ),
}


def seed_granular_permissions(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    Role = apps.get_model("core", "Role")
    content_type, _ = ContentType.objects.get_or_create(
        app_label="core",
        model="erpaccess",
    )
    for codename, name in NEW_PERMISSIONS.items():
        Permission.objects.get_or_create(
            content_type=content_type,
            codename=codename,
            defaults={"name": name},
        )

    permissions = {
        permission.codename: permission
        for permission in Permission.objects.filter(content_type=content_type)
    }
    for role in Role.objects.all():
        assigned = set(role.permissions.values_list("codename", flat=True))
        additions = {
            permissions[code]
            for legacy, codes in LEGACY_ACTIONS.items()
            if legacy in assigned
            for code in codes
            if code in permissions
        }
        if additions:
            role.permissions.add(*additions)


class Migration(migrations.Migration):
    dependencies = [("core", "0010_role_permission_dependencies")]

    operations = [
        migrations.RunPython(
            seed_granular_permissions,
            migrations.RunPython.noop,
        )
    ]
