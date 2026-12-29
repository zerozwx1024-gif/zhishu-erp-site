from rest_framework.permissions import BasePermission


ERP_PERMISSIONS = {
    "organization.view": "查看组织",
    "organization.manage": "管理组织（兼容旧权限）",
    "organization.create": "新建组织",
    "organization.update": "修改组织",
    "organization.delete": "删除组织",
    "department.view": "查看部门",
    "department.manage": "管理部门（兼容旧权限）",
    "department.create": "新建部门",
    "department.update": "修改部门",
    "department.delete": "删除部门",
    "user.view": "查看用户",
    "user.manage": "管理用户（兼容旧权限）",
    "user.create": "新建用户",
    "user.update": "修改用户",
    "user.delete": "删除用户",
    "user.field.contact": "查看用户联系方式",
    "role.view": "查看角色",
    "role.manage": "管理角色（兼容旧权限）",
    "role.create": "新建角色",
    "role.update": "修改角色",
    "role.delete": "删除角色",
    "account.view": "查看账号",
    "account.manage": "管理账号（兼容旧权限）",
    "account.create": "新建账号",
    "account.update": "修改账号及密码",
    "account.delete": "删除账号",
    "account.reveal_password": "查看账号明文密码",
    "account.field.contact": "查看账号联系方式",
    "account.field.last_login_ip": "查看最后登录 IP",
    "online.view": "查看在线表",
    "online.manage": "管理在线表（兼容旧权限）",
    "online.import": "导入在线表数据",
    "online.update": "修改在线表业务数据",
    "online.ai_generate": "触发 AI Listing 生成",
    "online.field.sample": "查看竞品样本列",
    "online.field.prompt": "查看 Prompt 数据列",
    "online.field.listing": "查看 Listing 结果列",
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
    "prompt.manage": "管理 AI 配置",
    "proxy.manage": "管理代理配置",
    "audit.view": "查看审计日志",
}

ONLINE_PERMISSION_CHILDREN = (
    {
        "key": "import-records",
        "label": "导入记录",
        "visibility": "online.import_records.view",
        "actions": (
            "online.import",
            "online.import_records.detail",
        ),
        "fields": (),
    },
    {
        "key": "rpa-dashboard",
        "label": "反馈数据看板",
        "visibility": "online.dashboard.view",
        "actions": (),
        "fields": (),
    },
    {
        "key": "rpa-summary",
        "label": "总表",
        "visibility": "online.summary.view",
        "actions": (
            "online.summary.update",
            "online.summary.delete",
        ),
        "fields": (),
    },
    {
        "key": "ai-listing",
        "label": "AI Listing 生成",
        "visibility": "online.ai_listing.view",
        "actions": (
            "online.ai_listing.update",
            "online.ai_generate",
            "online.ai_listing.select",
            "online.ai_listing.sample_source",
            "online.ai_listing.export",
        ),
        "fields": (
            "online.field.sample",
            "online.field.prompt",
            "online.field.listing",
        ),
    },
    {
        "key": "upload-store",
        "label": "上传店铺",
        "visibility": "online.upload_store.view",
        "actions": (
            "online.upload_store.update",
            "online.upload_store.reset",
        ),
        "fields": (),
    },
    {
        "key": "restock-test",
        "label": "发补货测试",
        "visibility": "online.restock_test.view",
        "actions": (
            "online.restock_test.update",
            "online.restock_test.reset",
        ),
        "fields": (),
    },
    {
        "key": "ad-open",
        "label": "开广告",
        "visibility": "online.ad_open.view",
        "actions": (
            "online.ad_open.update",
            "online.ad_open.keywords",
            "online.ad_open.reset",
        ),
        "fields": (),
    },
    {
        "key": "upload-video",
        "label": "上传视频",
        "visibility": "online.upload_video.view",
        "actions": (
            "online.upload_video.update",
            "online.upload_video.reset",
        ),
        "fields": (),
    },
)

ERP_PERMISSION_GROUPS = (
    {
        "key": "organization",
        "label": "组织管理",
        "menus": [
            {
                "key": "organization-structure",
                "label": "组织架构",
                "visibility": "organization.view",
                "actions": (
                    "organization.create",
                    "organization.update",
                    "organization.delete",
                ),
                "fields": (),
            },
            {
                "key": "organization-departments",
                "label": "部门管理",
                "visibility": "department.view",
                "actions": (
                    "department.create",
                    "department.update",
                    "department.delete",
                ),
                "fields": (),
            },
            {
                "key": "organization-accounts",
                "label": "账号管理",
                "visibility": "account.view",
                "actions": (
                    "account.create",
                    "account.update",
                    "account.delete",
                    "account.reveal_password",
                ),
                "fields": (
                    "account.field.contact",
                    "account.field.last_login_ip",
                ),
            },
            {
                "key": "organization-users",
                "label": "用户管理",
                "visibility": "user.view",
                "actions": (
                    "user.create",
                    "user.update",
                    "user.delete",
                ),
                "fields": ("user.field.contact",),
            },
            {
                "key": "organization-roles",
                "label": "角色管理",
                "visibility": "role.view",
                "actions": (
                    "role.create",
                    "role.update",
                    "role.delete",
                ),
                "fields": (),
            },
        ],
    },
    {
        "key": "online",
        "label": "在线表",
        "menus": [
            {
                "key": "online-amazon-automation",
                "label": "全自动化",
                "children": ONLINE_PERMISSION_CHILDREN,
            },
        ],
    },
    {
        "key": "system",
        "label": "系统配置",
        "menus": [
            {
                "key": "system-ai-config",
                "label": "AI 配置",
                "visibility": "prompt.manage",
                "actions": (),
                "fields": (),
            },
            {
                "key": "system-proxy-config",
                "label": "代理配置",
                "visibility": "proxy.manage",
                "actions": (),
                "fields": (),
            },
            {
                "key": "system-audit",
                "label": "审计日志",
                "visibility": "audit.view",
                "actions": (),
                "fields": (),
            },
        ],
    },
)

ONLINE_COMPONENT_VIEW_CODES = tuple(
    child["visibility"] for child in ONLINE_PERMISSION_CHILDREN
)
ONLINE_COMPONENT_ACTION_CODES = tuple(
    code
    for child in ONLINE_PERMISSION_CHILDREN
    for code in child["actions"]
)
ONLINE_UPDATE_COMPATIBILITY_CODES = (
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

PERMISSION_DEPENDENCIES = {
    "organization.manage": {"organization.view"},
    "department.manage": {"department.view"},
    "user.manage": {"user.view"},
    "role.manage": {"role.view"},
    "account.manage": {"account.view"},
    "online.manage": {"online.view"},
}

for _resource in ("organization", "department", "user", "role", "account"):
    for _action in ("create", "update", "delete"):
        PERMISSION_DEPENDENCIES[f"{_resource}.{_action}"] = {
            f"{_resource}.view"
        }
PERMISSION_DEPENDENCIES["account.reveal_password"] = {
    "account.view",
}
for child in ONLINE_PERMISSION_CHILDREN:
    PERMISSION_DEPENDENCIES[child["visibility"]] = {"online.view"}
    for _action in child["actions"]:
        PERMISSION_DEPENDENCIES[_action] = {child["visibility"]}

PERMISSION_DEPENDENCIES.update({
    "user.field.contact": {"user.view"},
    "account.field.contact": {"account.view"},
    "account.field.last_login_ip": {"account.view"},
    "online.field.sample": {"online.view"},
    "online.field.prompt": {"online.view"},
    "online.field.listing": {"online.view"},
    "online.ai_listing.export": {
        "online.ai_listing.view",
        "online.field.listing",
    },
    "online.update": set(ONLINE_UPDATE_COMPATIBILITY_CODES),
    "online.manage": {
        "online.view",
        *ONLINE_COMPONENT_VIEW_CODES,
        *ONLINE_COMPONENT_ACTION_CODES,
    },
})


def normalize_permission_codes(codes) -> set[str]:
    normalized = {code for code in codes if code in ERP_PERMISSIONS}
    changed = True
    while changed:
        changed = False
        for code in tuple(normalized):
            dependencies = PERMISSION_DEPENDENCIES.get(code, set())
            if not dependencies.issubset(normalized):
                normalized.update(dependencies)
                changed = True
    return normalized


def permission_leaf_payload(node, labels):
    visibility = node.get("visibility", "")
    return {
        "key": node["key"],
        "label": node["label"],
        "visibility": visibility,
        "visibility_label": labels.get(visibility, ""),
        "actions": [
            {
                "code": code,
                "label": labels[code],
            }
            for code in node.get("actions", ())
        ],
        "fields": [
            {
                "code": code,
                "label": labels[code],
            }
            for code in node.get("fields", ())
        ],
    }


def permission_groups_payload():
    labels = ERP_PERMISSIONS
    return [
        {
            "key": group["key"],
            "label": group["label"],
            "menus": [
                {
                    **permission_leaf_payload(menu, labels),
                    "children": [
                        permission_leaf_payload(child, labels)
                        for child in menu.get("children", ())
                    ],
                }
                for menu in group["menus"]
            ],
        }
        for group in ERP_PERMISSION_GROUPS
    ]


def account_has_permission(account, codename: str) -> bool:
    if not account or not account.is_authenticated:
        return False
    if account.is_super_admin:
        return True
    assigned = set(account.roles.filter(
        status="active",
    ).values_list("permissions__codename", flat=True))
    required = {codename}
    changed = True
    while changed:
        changed = False
        for code in tuple(required):
            dependencies = PERMISSION_DEPENDENCIES.get(code, set())
            if not dependencies.issubset(required):
                required.update(dependencies)
                changed = True
    return required.issubset(assigned)


class ERPActionPermission(BasePermission):
    message = "当前账号没有执行此操作的权限"

    def has_permission(self, request, view):
        required = getattr(view, "permission_by_action", {}).get(
            getattr(view, "action", None)
        )
        if not required:
            return True
        alternatives = [item.strip() for item in required.split("|") if item.strip()]
        if any(
            account_has_permission(request.user, codename)
            for codename in alternatives
        ):
            return True

        from .audit import record_audit

        record_audit(
            request,
            action="permission_denied",
            resource_type=getattr(view, "audit_resource", ""),
            detail=required,
            success=False,
        )
        return False


class AuditViewPermission(BasePermission):
    message = "当前账号没有查看审计日志的权限"

    def has_permission(self, request, view):
        return account_has_permission(request.user, "audit.view")
