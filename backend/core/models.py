import uuid

from django.contrib.auth.hashers import check_password as django_check_password
from django.contrib.auth.hashers import identify_hasher, make_password
from django.contrib.auth.models import Permission
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from .password_vault import encrypt_password


def audit_event_id():
    return uuid.uuid4().hex


class CommonStatus(models.TextChoices):
    ACTIVE = "active", "启用"
    DISABLED = "disabled", "停用"


class Organization(models.Model):
    name = models.CharField("组织名称", max_length=100)
    code = models.CharField("组织编码", max_length=50, unique=True)
    is_system = models.BooleanField("系统预置", default=False)
    parent = models.ForeignKey(
        "self", verbose_name="上级组织", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="children",
    )
    leader = models.ForeignKey(
        "User", verbose_name="负责人", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="led_organizations",
    )
    status = models.CharField("状态", max_length=20, choices=CommonStatus.choices, default=CommonStatus.ACTIVE)
    sort = models.PositiveIntegerField("排序", default=0)
    remark = models.TextField("备注", blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "erp_organization"
        ordering = ["sort", "id"]
        verbose_name = "组织"
        verbose_name_plural = "组织"

    def __str__(self):
        return f"{self.name} ({self.code})"


class Department(models.Model):
    organization = models.ForeignKey(
        Organization, verbose_name="所属组织", on_delete=models.CASCADE, related_name="departments",
    )
    parent = models.ForeignKey(
        "self", verbose_name="上级部门", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="children",
    )
    name = models.CharField("部门名称", max_length=100)
    code = models.CharField("部门编码", max_length=50)
    leader = models.ForeignKey(
        "User", verbose_name="部门负责人", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="led_departments",
    )
    status = models.CharField("状态", max_length=20, choices=CommonStatus.choices, default=CommonStatus.ACTIVE)
    sort = models.PositiveIntegerField("排序", default=0)
    remark = models.TextField("备注", blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "erp_department"
        ordering = ["sort", "id"]
        unique_together = [("organization", "code")]
        verbose_name = "部门"
        verbose_name_plural = "部门"

    def __str__(self):
        return f"{self.name} ({self.code})"


class User(models.Model):
    class Gender(models.TextChoices):
        MALE = "male", "男"
        FEMALE = "female", "女"
        OTHER = "other", "其他"

    employee_no = models.CharField("工号", max_length=50, unique=True)
    name = models.CharField("姓名", max_length=50)
    gender = models.CharField("性别", max_length=10, choices=Gender.choices, default=Gender.MALE)
    mobile = models.CharField("手机号", max_length=30, blank=True)
    email = models.EmailField("邮箱", blank=True)
    position = models.CharField("职位", max_length=100, blank=True)
    organization = models.ForeignKey(
        Organization, verbose_name="所属组织", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="users",
    )
    department = models.ForeignKey(
        Department, verbose_name="所属部门", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="users",
    )
    status = models.CharField("状态", max_length=20, choices=CommonStatus.choices, default=CommonStatus.ACTIVE)
    hire_date = models.DateField("入职日期", null=True, blank=True)
    remark = models.TextField("备注", blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "erp_user"
        ordering = ["employee_no"]
        verbose_name = "用户"
        verbose_name_plural = "用户"

    def __str__(self):
        return f"{self.name} ({self.employee_no})"


class Role(models.Model):
    name = models.CharField("角色名称", max_length=50, unique=True)
    code = models.CharField("角色编码", max_length=50, unique=True)
    description = models.TextField("角色描述", blank=True)
    status = models.CharField("状态", max_length=20, choices=CommonStatus.choices, default=CommonStatus.ACTIVE)
    sort = models.PositiveIntegerField("排序", default=0)
    permissions = models.ManyToManyField(
        Permission, verbose_name="权限", blank=True, related_name="erp_roles",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "erp_role"
        ordering = ["sort", "id"]
        verbose_name = "角色"
        verbose_name_plural = "角色"

    def __str__(self):
        return f"{self.name} ({self.code})"


class Account(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "启用"
        DISABLED = "disabled", "停用"
        LOCKED = "locked", "锁定"

    username_validator = RegexValidator(
        regex=r"^[\w\u3400-\u4dbf\u4e00-\u9fff·.@ -]{2,64}$",
        message="账号只能使用姓名中的文字、字母、数字、空格及 _ · . @ -，长度为 2-64 位",
    )

    username = models.CharField("登录账号", max_length=64, unique=True, validators=[username_validator])
    password = models.CharField("登录密码", max_length=128)
    password_ciphertext = models.TextField("密码密文", blank=True, default="")
    user = models.OneToOneField(
        User, verbose_name="绑定用户", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="account",
    )
    email = models.EmailField("邮箱", blank=True)
    mobile = models.CharField("手机号", max_length=30, blank=True)
    avatar = models.TextField("头像", blank=True, default="")
    roles = models.ManyToManyField(Role, verbose_name="所属角色", blank=True, related_name="accounts")
    status = models.CharField("状态", max_length=20, choices=Status.choices, default=Status.ACTIVE)
    is_super_admin = models.BooleanField("超级管理员", default=False)
    must_change_password = models.BooleanField("必须修改密码", default=False)
    token_version = models.PositiveIntegerField("凭证版本", default=0)
    failed_login_count = models.PositiveIntegerField("连续登录失败次数", default=0)
    failed_login_window_started_at = models.DateTimeField(
        "登录失败计数窗口开始时间", null=True, blank=True
    )
    locked_until = models.DateTimeField("自动锁定截止时间", null=True, blank=True)
    last_login_at = models.DateTimeField("最后登录时间", null=True, blank=True)
    last_login_ip = models.GenericIPAddressField("最后登录IP", null=True, blank=True)
    password_updated_at = models.DateTimeField("密码更新时间", null=True, blank=True)
    remark = models.TextField("备注", blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "erp_account"
        ordering = ["-created_at"]
        verbose_name = "账号"
        verbose_name_plural = "账号"

    def __str__(self):
        return self.username

    def set_password(self, raw_password):
        self.password = make_password(raw_password)
        self.password_ciphertext = encrypt_password(raw_password)
        self.password_updated_at = timezone.now()
        self.token_version += 1

    def check_password(self, raw_password):
        return django_check_password(raw_password, self.password)

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def save(self, *args, **kwargs):
        if self.password:
            try:
                identify_hasher(self.password)
            except ValueError:
                self.set_password(self.password)
        super().save(*args, **kwargs)


class AuditLog(models.Model):
    source_event_id = models.CharField(
        "来源事件 ID", unique=True, null=True, blank=True, editable=False,
        max_length=32,
    )
    actor_id = models.PositiveBigIntegerField("操作账号 ID", null=True, blank=True)
    actor_username = models.CharField("操作账号", max_length=64, blank=True)
    action = models.CharField("操作", max_length=80)
    resource_type = models.CharField("资源类型", max_length=80, blank=True)
    resource_id = models.CharField("资源 ID", max_length=80, blank=True)
    before = models.JSONField("变更前", default=dict, blank=True)
    after = models.JSONField("变更后", default=dict, blank=True)
    detail = models.CharField("说明", max_length=1000, blank=True)
    success = models.BooleanField("成功", default=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    request_id = models.CharField("请求 ID", max_length=64, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "erp_audit_log"
        ordering = ["-created_at", "-id"]
        verbose_name = "审计日志"
        verbose_name_plural = "审计日志"
        indexes = [
            models.Index(fields=["actor_id", "created_at"]),
            models.Index(fields=["resource_type", "resource_id"]),
            models.Index(fields=["action", "created_at"]),
        ]


class AuditOutboxEvent(models.Model):
    event_id = models.CharField(
        "事件 ID", max_length=32, default=audit_event_id,
        unique=True, editable=False,
    )
    actor_id = models.PositiveBigIntegerField("操作账号 ID", null=True, blank=True)
    actor_username = models.CharField("操作账号", max_length=64, blank=True)
    action = models.CharField("操作", max_length=80)
    resource_type = models.CharField("资源类型", max_length=80, blank=True)
    resource_id = models.CharField("资源 ID", max_length=80, blank=True)
    before = models.JSONField("变更前", default=dict, blank=True)
    after = models.JSONField("变更后", default=dict, blank=True)
    detail = models.CharField("说明", max_length=1000, blank=True)
    success = models.BooleanField("成功", default=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    request_id = models.CharField("请求 ID", max_length=64, blank=True)
    attempts = models.PositiveIntegerField("投递次数", default=0)
    last_error = models.CharField("最后错误", max_length=1000, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    processed_at = models.DateTimeField("投递完成时间", null=True, blank=True)

    class Meta:
        db_table = "erp_audit_outbox"
        ordering = ["id"]
        verbose_name = "审计 Outbox"
        verbose_name_plural = "审计 Outbox"
        indexes = [
            models.Index(fields=["processed_at", "created_at"]),
        ]


class LoginRateLimit(models.Model):
    scope = models.CharField("限流范围", max_length=20)
    key_hash = models.CharField("限流键哈希", max_length=64)
    attempts = models.PositiveIntegerField("窗口内次数", default=0)
    window_started_at = models.DateTimeField("窗口开始时间")
    blocked_until = models.DateTimeField("阻断截止时间", null=True, blank=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "erp_login_rate_limit"
        verbose_name = "登录限流"
        verbose_name_plural = "登录限流"
        constraints = [
            models.UniqueConstraint(
                fields=["scope", "key_hash"],
                name="uq_login_rate_limit_scope_key",
            ),
        ]
        indexes = [
            models.Index(fields=["blocked_until"]),
            models.Index(fields=["updated_at"]),
        ]


class TranslationCache(models.Model):
    cache_key = models.CharField("缓存键", max_length=64, unique=True)
    translated_text = models.TextField("译文")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    last_used_at = models.DateTimeField("最后使用时间", auto_now=True)

    class Meta:
        db_table = "erp_translation_cache"
        verbose_name = "翻译缓存"
        verbose_name_plural = "翻译缓存"
        indexes = [
            models.Index(fields=["last_used_at"]),
        ]


class OnlinePreferenceTemplate(models.Model):
    class TemplateType(models.TextChoices):
        COLUMNS = "columns", "列配置"
        EXPORTS = "exports", "导出列配置"
        CONTROLS = "controls", "筛选搜索控制"
        WIDTHS = "widths", "列宽"

    account = models.ForeignKey(
        Account,
        verbose_name="所属账号",
        on_delete=models.CASCADE,
        related_name="online_preference_templates",
    )
    template_type = models.CharField(
        "模板类型",
        max_length=20,
        choices=TemplateType.choices,
    )
    table_key = models.CharField("表格标识", max_length=64)
    name = models.CharField("模板名称", max_length=40)
    config = models.JSONField("模板配置", default=dict)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "erp_online_preference_template"
        verbose_name = "在线表个人模板"
        verbose_name_plural = "在线表个人模板"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["account", "template_type", "table_key", "name"],
                name="uq_online_template_account_type_table_name",
            ),
        ]
        indexes = [
            models.Index(
                fields=["account", "template_type", "table_key"],
                name="idx_online_template_scope",
            ),
        ]
