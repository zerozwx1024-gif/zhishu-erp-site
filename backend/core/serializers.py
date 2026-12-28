import math
import re

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from .models import (
    Account,
    AuditLog,
    Department,
    OnlinePreferenceTemplate,
    Organization,
    Role,
    User,
)
from .permissions import (
    ERP_PERMISSIONS,
    account_has_permission,
    normalize_permission_codes,
)


def ensure_no_cycle(instance, parent, label):
    if not parent or not instance or not instance.pk:
        return
    current = parent
    visited = set()
    while current:
        if current.pk == instance.pk:
            raise serializers.ValidationError(f"{label}不能形成循环层级")
        if current.pk in visited:
            raise serializers.ValidationError(f"{label}层级数据存在循环")
        visited.add(current.pk)
        current = current.parent


def available_account_username(base, exclude_pk=None):
    used = Account.objects.all()
    if exclude_pk:
        used = used.exclude(pk=exclude_pk)
    if not used.filter(username=base).exists():
        return base
    index = 2
    while True:
        suffix = f"-{index}"
        candidate = f"{base[:64 - len(suffix)]}{suffix}"
        if not used.filter(username=candidate).exists():
            return candidate
        index += 1


class OrganizationSerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)
    leader_name = serializers.CharField(source="leader.name", read_only=True, default=None)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    children_count = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = "__all__"
        read_only_fields = ("created_at", "updated_at")

    def get_children_count(self, obj):
        return getattr(obj, "_children_count", obj.children.count())

    def validate_parent(self, value):
        ensure_no_cycle(self.instance, value, "上级组织")
        return value

    def validate(self, attrs):
        if self.instance and self.instance.is_system:
            protected = {"code", "parent", "status", "sort"}
            changed = {
                field
                for field in protected
                if field in attrs and attrs[field] != getattr(self.instance, field)
            }
            if changed:
                raise serializers.ValidationError("系统预置组织的关键字段不可修改")
        return attrs


class DepartmentSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)
    leader_name = serializers.CharField(source="leader.name", read_only=True, default=None)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = "__all__"
        read_only_fields = ("created_at", "updated_at")

    def get_member_count(self, obj):
        return getattr(obj, "_member_count", obj.users.count())

    def validate_parent(self, value):
        ensure_no_cycle(self.instance, value, "上级部门")
        return value

    def validate(self, attrs):
        organization = attrs.get(
            "organization", getattr(self.instance, "organization", None)
        )
        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        if parent and organization and parent.organization_id != organization.pk:
            raise serializers.ValidationError({"parent": "上级部门必须属于同一组织"})
        return attrs


class UserSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    gender_display = serializers.CharField(source="get_gender_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    account_username = serializers.SerializerMethodField()
    account_is_super_admin = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = "__all__"
        read_only_fields = ("created_at", "updated_at")

    def get_account_username(self, obj):
        account = getattr(obj, "account", None)
        return account.username if account else None

    def get_account_is_super_admin(self, obj):
        account = getattr(obj, "account", None)
        return bool(account and account.is_super_admin)

    def validate(self, attrs):
        organization = attrs.get(
            "organization", getattr(self.instance, "organization", None)
        )
        department = attrs.get(
            "department", getattr(self.instance, "department", None)
        )
        if department and organization and department.organization_id != organization.pk:
            raise serializers.ValidationError(
                {"department": "所属部门必须属于所选组织"}
            )
        if department and not organization:
            raise serializers.ValidationError(
                {"organization": "选择部门时必须同时选择所属组织"}
            )
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if (
            request
            and not account_has_permission(
                request.user, "user.field.contact"
            )
        ):
            data.pop("mobile", None)
            data.pop("email", None)
        return data


class RoleSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    account_count = serializers.SerializerMethodField()
    permission_count = serializers.SerializerMethodField()
    permission_codes = serializers.ListField(
        child=serializers.CharField(),
        write_only=True,
        required=False,
    )
    selected_permission_codes = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = "__all__"
        read_only_fields = ("created_at", "updated_at", "permissions")

    def validate_name(self, value):
        name = value.strip()
        if not name:
            raise serializers.ValidationError("请输入角色名称")
        return name

    def validate_code(self, value):
        code = value.strip().upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]{0,49}", code):
            raise serializers.ValidationError(
                "编码需以大写字母开头，只能包含大写字母、数字、下划线和连字符"
            )
        return code

    def validate_description(self, value):
        return value.strip()

    def get_account_count(self, obj):
        return obj.accounts.count()

    def get_permission_count(self, obj):
        return obj.permissions.count()

    def get_selected_permission_codes(self, obj):
        return sorted(
            code
            for code in obj.permissions.values_list("codename", flat=True)
            if code in ERP_PERMISSIONS
        )

    def validate_permission_codes(self, value):
        unknown = sorted(set(value) - set(ERP_PERMISSIONS))
        if unknown:
            raise serializers.ValidationError(f"未知权限：{', '.join(unknown)}")
        value = normalize_permission_codes(value)
        request = self.context.get("request")
        if request and not request.user.is_super_admin:
            missing = sorted(
                code
                for code in set(value)
                if not account_has_permission(request.user, code)
            )
            if missing:
                raise serializers.ValidationError(
                    f"不能授予自己不具备的权限：{', '.join(missing)}"
                )
        return sorted(value)

    def _set_permissions(self, role, codes):
        if codes is None:
            return
        permissions = Permission.objects.filter(
            content_type__app_label="core",
            content_type__model="erpaccess",
            codename__in=codes,
        )
        role.permissions.set(permissions)

    @transaction.atomic
    def create(self, validated_data):
        codes = validated_data.pop("permission_codes", None)
        role = super().create(validated_data)
        self._set_permissions(role, codes)
        return role

    @transaction.atomic
    def update(self, instance, validated_data):
        codes = validated_data.pop("permission_codes", None)
        role = super().update(instance, validated_data)
        self._set_permissions(role, codes)
        return role


class AccountSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        required=False,
        allow_blank=False,
        max_length=64,
    )
    password = serializers.CharField(
        write_only=True, required=False, allow_blank=False, min_length=8, max_length=64,
        style={"input_type": "password"},
    )
    user_name = serializers.SerializerMethodField()
    user_employee_no = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()
    organization_name = serializers.SerializerMethodField()
    role_names = serializers.SerializerMethodField()
    role_codes = serializers.SerializerMethodField()
    permission_codes = serializers.SerializerMethodField()
    password_revealable = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Account
        fields = (
            "id", "username", "password", "user", "email", "mobile", "avatar", "roles",
            "status", "is_super_admin", "last_login_at", "last_login_ip",
            "password_updated_at", "must_change_password", "remark",
            "created_at", "updated_at",
            "user_name", "user_employee_no", "department_name",
            "organization_name", "role_names",
            "role_codes",
            "permission_codes", "password_revealable", "status_display",
        )
        read_only_fields = (
            "last_login_at", "last_login_ip", "password_updated_at",
            "created_at", "updated_at",
        )

    def get_user_name(self, obj):
        return obj.user.name if obj.user else None

    def get_user_employee_no(self, obj):
        return obj.user.employee_no if obj.user else None

    def get_department_name(self, obj):
        return obj.user.department.name if obj.user and obj.user.department else None

    def get_organization_name(self, obj):
        return obj.user.organization.name if obj.user and obj.user.organization else None

    def get_role_names(self, obj):
        return [role.name for role in obj.roles.all()]

    def get_role_codes(self, obj):
        return [
            role.code
            for role in obj.roles.all()
            if role.status == "active"
        ]

    def get_permission_codes(self, obj):
        if obj.is_super_admin:
            return sorted(ERP_PERMISSIONS)
        return sorted({
            code
            for code in obj.roles.filter(
                status="active",
                permissions__codename__in=ERP_PERMISSIONS,
            ).values_list("permissions__codename", flat=True)
            if code
        })

    def get_password_revealable(self, obj):
        return bool(obj.password_ciphertext)

    def validate_password(self, value):
        try:
            validate_password(value)
        except Exception as exc:
            messages = getattr(exc, "messages", [str(exc)])
            raise serializers.ValidationError(messages)
        return value

    def validate(self, attrs):
        password = attrs.get("password")
        request = self.context.get("request")
        if self.instance is None and not password:
            raise serializers.ValidationError({"password": "新建账号必须设置登录密码"})

        user = attrs.get("user", getattr(self.instance, "user", None))
        if user:
            queryset = Account.objects.filter(user=user)
            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)
            if queryset.exists():
                raise serializers.ValidationError({"user": "该用户已绑定其他登录账号"})
        requested_username = str(
            attrs.get(
                "username",
                getattr(self.instance, "username", ""),
            )
            or ""
        ).strip()
        username = str(user.name if user else "").strip()
        if not username:
            username = requested_username
        if not username:
            raise serializers.ValidationError({"username": "请输入登录账号"})
        try:
            Account.username_validator(username)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                {"username": exc.messages}
            ) from exc
        if user:
            keep_existing_username = (
                self.instance
                and self.instance.user_id == user.pk
                and (
                    self.instance.username == username
                    or self.instance.username.startswith(f"{username}-")
                )
            )
            username = (
                self.instance.username
                if keep_existing_username
                else available_account_username(
                    username,
                    getattr(self.instance, "pk", None),
                )
            )
        else:
            duplicate_username = Account.objects.filter(username=username)
            if self.instance:
                duplicate_username = duplicate_username.exclude(
                    pk=self.instance.pk
                )
            if duplicate_username.exists():
                raise serializers.ValidationError(
                    {"username": "该登录账号已存在"}
                )
        attrs["username"] = username
        if (
            self.instance
            and self.instance.is_super_admin
            and request
            and not request.user.is_super_admin
        ):
            raise serializers.ValidationError("只有超级管理员可以修改超级管理员账号")
        roles = attrs.get("roles")
        if request and not request.user.is_super_admin and roles is not None:
            requested_permissions = (
                set(roles.values_list("permissions__codename", flat=True))
                if hasattr(roles, "values_list")
                else {
                    permission.codename
                    for role in roles
                    for permission in role.permissions.all()
                }
            )
            missing = sorted(
                code
                for code in requested_permissions
                if code in ERP_PERMISSIONS
                and not account_has_permission(request.user, code)
            )
            if missing:
                raise serializers.ValidationError(
                    {"roles": f"不能授予自己不具备的权限：{', '.join(missing)}"}
                )
        if "is_super_admin" in attrs:
            if (
                attrs["is_super_admin"]
                and request
                and not request.user.is_super_admin
            ):
                raise serializers.ValidationError(
                    {"is_super_admin": "只有超级管理员可以修改该字段"}
                )
            if (
                request
                and self.instance
                and self.instance.pk == request.user.pk
                and attrs["is_super_admin"] != self.instance.is_super_admin
            ):
                raise serializers.ValidationError(
                    {"is_super_admin": "不能通过账号编辑修改自己的超级管理员状态"}
                )
        if self.instance and self.instance.is_super_admin:
            next_super = attrs.get("is_super_admin", self.instance.is_super_admin)
            next_status = attrs.get("status", self.instance.status)
            if (
                (not next_super or next_status != Account.Status.ACTIVE)
                and Account.objects.filter(
                    is_super_admin=True,
                    status=Account.Status.ACTIVE,
                ).count()
                <= 1
            ):
                raise serializers.ValidationError(
                    "不能停用或降权最后一个启用的超级管理员"
                )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("password")
        roles = validated_data.pop("roles", [])
        account = Account(**validated_data)
        account.set_password(password)
        account.save()
        if roles:
            account.roles.set(roles)
        return account

    @transaction.atomic
    def update(self, instance, validated_data):
        roles = validated_data.pop("roles", None)
        password = validated_data.pop("password", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password:
            instance.set_password(password)
            instance.must_change_password = False
            instance.failed_login_count = 0
            instance.failed_login_window_started_at = None
            instance.locked_until = None
            instance.save(
                update_fields=[
                    *validated_data,
                    "password",
                    "password_ciphertext",
                    "password_updated_at",
                    "must_change_password",
                    "token_version",
                    "failed_login_count",
                    "failed_login_window_started_at",
                    "locked_until",
                    "updated_at",
                ]
            )
        else:
            instance.save()
        if roles is not None:
            instance.roles.set(roles)
        return instance

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if not request:
            return data
        if not account_has_permission(
            request.user, "account.field.contact"
        ):
            data.pop("email", None)
            data.pop("mobile", None)
        if not account_has_permission(
            request.user, "account.field.last_login_ip"
        ):
            data.pop("last_login_ip", None)
        return data


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"
        read_only_fields = tuple(field.name for field in AuditLog._meta.fields)


class OnlinePreferenceTemplateSerializer(serializers.ModelSerializer):
    ALLOWED_TABLE_KEYS = {
        "temp-sheet",
        "rpa-summary-compact-v6",
        "upload-store",
        "restock-test",
        "ad-open",
        "upload-video",
    }
    COLUMN_LIST_FIELDS = {
        "hiddenKeys",
        "pinnedKeys",
        "rightPinnedKeys",
        "columnOrder",
    }
    CONTROL_MODES = {"filter", "search", "display"}
    MIN_WIDTH = 40
    MAX_WIDTH = 1200

    class Meta:
        model = OnlinePreferenceTemplate
        fields = [
            "id",
            "template_type",
            "table_key",
            "name",
            "config",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        if self.instance:
            for field in ("template_type", "table_key"):
                if field in attrs and attrs[field] != getattr(self.instance, field):
                    raise serializers.ValidationError(
                        {field: "模板类型和表格标识创建后不能修改"}
                    )
        return attrs

    def validate_name(self, value):
        name = str(value or "").strip()
        if not name:
            raise serializers.ValidationError("模板名称不能为空")
        if len(name) > 40:
            raise serializers.ValidationError("模板名称不能超过 40 个字符")
        return name

    def validate_table_key(self, value):
        table_key = str(value or "").strip()
        if table_key not in self.ALLOWED_TABLE_KEYS:
            raise serializers.ValidationError("不支持的表格标识")
        return table_key

    @staticmethod
    def _validate_string_keys(value, label):
        if not isinstance(value, list) or len(value) > 1000:
            raise serializers.ValidationError(f"{label}必须是字符串数组")
        normalized = []
        for item in value:
            if not isinstance(item, str) or len(item) > 128:
                raise serializers.ValidationError(f"{label}包含无效字段")
            normalized.append(item.strip())
        return normalized

    def validate_config(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("模板配置必须是对象")
        template_type = self.initial_data.get("template_type")
        if self.instance:
            template_type = self.instance.template_type
        if template_type in {
            OnlinePreferenceTemplate.TemplateType.COLUMNS,
            OnlinePreferenceTemplate.TemplateType.EXPORTS,
        }:
            if set(value) - self.COLUMN_LIST_FIELDS:
                raise serializers.ValidationError("列模板包含不支持的配置项")
            return {
                key: self._validate_string_keys(value.get(key, []), key)
                for key in self.COLUMN_LIST_FIELDS
            }
        if template_type == OnlinePreferenceTemplate.TemplateType.CONTROLS:
            if set(value) != {"columnControls"}:
                raise serializers.ValidationError("筛选搜索模板配置不完整")
            controls = value.get("columnControls")
            if not isinstance(controls, dict) or len(controls) > 1000:
                raise serializers.ValidationError("筛选搜索配置无效")
            normalized = {}
            for key, mode in controls.items():
                if (
                    not isinstance(key, str)
                    or not key.strip()
                    or len(key) > 128
                    or mode not in self.CONTROL_MODES
                ):
                    raise serializers.ValidationError("筛选搜索配置无效")
                normalized[key.strip()] = mode
            return {"columnControls": normalized}
        if template_type == OnlinePreferenceTemplate.TemplateType.WIDTHS:
            if set(value) != {"columnWidths"}:
                raise serializers.ValidationError("列宽模板配置不完整")
            widths = value.get("columnWidths")
            if not isinstance(widths, dict) or len(widths) > 1000:
                raise serializers.ValidationError("列宽配置无效")
            normalized = {}
            for key, width in widths.items():
                if not isinstance(key, str) or not key.strip() or len(key) > 128:
                    raise serializers.ValidationError("列宽配置无效")
                if (
                    isinstance(width, bool)
                    or not isinstance(width, (int, float))
                    or not math.isfinite(width)
                    or not self.MIN_WIDTH <= width <= self.MAX_WIDTH
                ):
                    raise serializers.ValidationError("列宽超出允许范围")
                normalized[key.strip()] = int(round(width))
            return {"columnWidths": normalized}
        raise serializers.ValidationError("不支持的模板类型")
