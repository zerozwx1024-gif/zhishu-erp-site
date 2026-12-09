from django.db import migrations


NEW_PERMISSIONS = {
    "online.import_records.view": "查看导入记录",
    "online.import_records.detail": "查看导入明细",
    "online.dashboard.view": "查看反馈数据看板",
    "online.summary.view": "查看总表",
    "online.summary.update": "编辑商品汇总资料",
    "online.summary.delete": "删除商品",
    "online.ai_listing.view": "查看 AI Listing 生成",
    "online.ai_listing.update": "修改 AI Listing 生成开关",
    "online.ai_listing.select": "写入 AI Listing 选择结果",
    "online.ai_listing.sample_source": "调整竞品样本来源",
    "online.ai_listing.export": "导出 AI Listing 结果",
    "online.upload_store.view": "查看上传店铺",
    "online.upload_store.update": "修改上传开关与上传资料",
    "online.upload_store.reset": "重置商品上传",
    "online.restock_test.view": "查看发补货测试",
    "online.restock_test.update": "修改发补货测试",
    "online.restock_test.reset": "重置发补货测试",
    "online.ad_open.view": "查看开广告",
    "online.ad_open.update": "修改广告开关与反馈",
    "online.ad_open.keywords": "编辑广告关键词",
    "online.ad_open.reset": "重新创建广告",
    "online.upload_video.view": "查看上传视频",
    "online.upload_video.update": "修改上传视频开关",
    "online.upload_video.reset": "重新上传视频",
}

VIEW_CODES = (
    "online.import_records.view",
    "online.dashboard.view",
    "online.summary.view",
    "online.ai_listing.view",
    "online.upload_store.view",
    "online.restock_test.view",
    "online.ad_open.view",
    "online.upload_video.view",
)

UPDATE_COMPATIBILITY_CODES = (
    "online.import_records.detail",
    "online.summary.update",
    "online.summary.delete",
    "online.ai_listing.update",
    "online.ai_listing.select",
    "online.ai_listing.sample_source",
    "online.upload_store.update",
    "online.upload_store.reset",
    "online.restock_test.update",
    "online.restock_test.reset",
    "online.ad_open.update",
    "online.ad_open.keywords",
    "online.ad_open.reset",
    "online.upload_video.update",
    "online.upload_video.reset",
)


def seed_component_permissions(apps, schema_editor):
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
        for permission in Permission.objects.filter(
            content_type=content_type,
            codename__in=NEW_PERMISSIONS,
        )
    }
    for role in Role.objects.all():
        assigned = set(
            role.permissions.values_list("codename", flat=True)
        )
        additions = set()
        if "online.view" in assigned:
            additions.update(VIEW_CODES)
            additions.add("online.import_records.detail")
        if "online.update" in assigned:
            additions.update(UPDATE_COMPATIBILITY_CODES)
        if "online.import" in assigned:
            additions.add("online.import_records.detail")
            additions.add("online.import_records.view")
        if "online.ai_generate" in assigned:
            additions.add("online.ai_listing.view")
            additions.add("online.ai_listing.update")
        if "online.field.listing" in assigned:
            additions.update(
                {
                    "online.ai_listing.view",
                    "online.ai_listing.export",
                }
            )
        if "online.manage" in assigned:
            additions.update(VIEW_CODES)
            additions.update(UPDATE_COMPATIBILITY_CODES)
        selected = [
            permissions[code]
            for code in additions
            if code in permissions
        ]
        if selected:
            role.permissions.add(*selected)


class Migration(migrations.Migration):
    dependencies = [("core", "0030_lingxing_ad_owner_unique")]

    operations = [
        migrations.RunPython(
            seed_component_permissions,
            migrations.RunPython.noop,
        ),
    ]
