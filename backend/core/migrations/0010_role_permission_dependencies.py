from django.db import migrations


DEPENDENCIES = {
    "organization.manage": "organization.view",
    "department.manage": "department.view",
    "user.manage": "user.view",
    "role.manage": "role.view",
    "account.manage": "account.view",
    "account.password_reset": "account.view",
    "online.manage": "online.view",
    "online.ai_generate": "online.view",
}


def add_view_dependencies(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    Role = apps.get_model("core", "Role")
    permissions = {
        permission.codename: permission
        for permission in Permission.objects.filter(
            content_type__app_label="core",
            content_type__model="erpaccess",
        )
    }
    for role in Role.objects.all():
        assigned = set(role.permissions.values_list("codename", flat=True))
        dependencies = {
            permissions[view_code]
            for action_code, view_code in DEPENDENCIES.items()
            if action_code in assigned and view_code in permissions
        }
        if dependencies:
            role.permissions.add(*dependencies)


class Migration(migrations.Migration):
    dependencies = [("core", "0009_online_ai_requester")]

    operations = [
        migrations.RunPython(
            add_view_dependencies,
            migrations.RunPython.noop,
        )
    ]
