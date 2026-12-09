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
    "prompt.manage": "管理 Prompt 配置",
    "audit.view": "查看审计日志",
}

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
                "visibility": "online.view",
                "children": (
                    {"key": "import-records", "label": "导入记录"},
                    {"key": "rpa-dashboard", "label": "反馈数据看板"},
                    {"key": "rpa-summary", "label": "总表"},
                    {"key": "ai-listing", "label": "AI Listing 生成"},
                    {"key": "upload-store", "label": "上传店铺"},
                    {"key": "restock-test", "label": "发补货测试"},
                    {"key": "ad-open", "label": "开广告"},
                    {"key": "upload-video", "label": "上传视频"},
                ),
                "actions": (
                    "online.import",
                    "online.update",
                    "online.ai_generate",
                ),
                "fields": (
                    "online.field.sample",
                    "online.field.prompt",
                    "online.field.listing",
                ),
            },
        ],
    },
    {
        "key": "system",
        "label": "系统配置",
        "menus": [
            {
                "key": "system-ai-prompt",
                "label": "Prompt 配置",
                "visibility": "prompt.manage",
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

PERMISSION_DEPENDENCIES = {
    "organization.manage": {"organization.view"},
    "department.manage": {"department.view"},
    "user.manage": {"user.view"},
    "role.manage": {"role.view"},
    "account.manage": {"account.view"},
    "online.manage": {"online.view"},
    "online.ai_generate": {"online.view"},
}

for _resource in ("organization", "department", "user", "role", "account"):
    for _action in ("create", "update", "delete"):
        PERMISSION_DEPENDENCIES[f"{_resource}.{_action}"] = {
            f"{_resource}.view"
        }
PERMISSION_DEPENDENCIES.update({
    "user.field.contact": {"user.view"},
    "account.field.contact": {"account.view"},
    "account.field.last_login_ip": {"account.view"},
    "online.import": {"online.view"},
    "online.update": {"online.view"},
    "online.field.sample": {"online.view"},
    "online.field.prompt": {"online.view"},
    "online.field.listing": {"online.view"},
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


def permission_groups_payload():
    labels = ERP_PERMISSIONS
    return [
        {
            "key": group["key"],
            "label": group["label"],
            "menus": [
                {
                    "key": menu["key"],
                    "label": menu["label"],
                    "visibility": menu["visibility"],
                    "visibility_label": labels[menu["visibility"]],
                    "children": [
                        {
                            "key": child["key"],
                            "label": child["label"],
                        }
                        for child in menu.get("children", ())
                    ],
                    "actions": [
                        {
                            "code": code,
                            "label": labels[code],
                        }
                        for code in menu["actions"]
                    ],
                    "fields": [
                        {
                            "code": code,
                            "label": labels[code],
                        }
                        for code in menu.get("fields", ())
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
