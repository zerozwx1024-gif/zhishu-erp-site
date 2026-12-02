from django.db import migrations

PRESET_CODE = "YWSZH"
PRESET_NAME = "义乌市展鸿供应链管理有限公司"


def seed_preset_organization(apps, schema_editor):
    Organization = apps.get_model("core", "Organization")
    organization, _ = Organization.objects.get_or_create(
        code=PRESET_CODE,
        defaults={"name": PRESET_NAME, "is_system": True, "status": "active"},
    )
    if organization.name != PRESET_NAME or not organization.is_system:
        organization.name = PRESET_NAME
        organization.is_system = True
        organization.save(update_fields=["name", "is_system"])


def unseed_preset_organization(apps, schema_editor):
    Organization = apps.get_model("core", "Organization")
    Organization.objects.filter(code=PRESET_CODE, is_system=True).update(is_system=False)


class Migration(migrations.Migration):
    dependencies = [("core", "0002_organization_is_system")]

    operations = [
        migrations.RunPython(seed_preset_organization, unseed_preset_organization),
    ]
