from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Count, F
from django.db.utils import DatabaseError
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .audit import instance_snapshot, record_audit
from .auth import DUMMY_PASSWORD_HASH, create_account_token, get_client_ip
from .login_security import (
    clear_login_identity_limit,
    login_rate_limit_retry_after,
    record_login_rate_failure,
)
from .models import (
    Account,
    AuditLog,
    Department,
    OnlinePreferenceTemplate,
    Organization,
    Role,
    User,
)
from .pagination import StandardPagination
from .password_vault import decrypt_password, encrypt_password
from .permissions import (
    ERP_PERMISSIONS,
    AuditViewPermission,
    ERPActionPermission,
    permission_groups_payload,
)
from .serializers import (
    AccountSerializer,
    AuditLogSerializer,
    DepartmentSerializer,
    OnlinePreferenceTemplateSerializer,
    OrganizationSerializer,
    RoleSerializer,
    UserSerializer,
)


def check_database():
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")


class HealthView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        database_status = "ok"

        try:
            check_database()
        except DatabaseError:
            database_status = "error"

        payload = {
            "status": "ok" if database_status == "ok" else "error",
            "service": "zhishu-erp-api",
            "environment": settings.APP_ENVIRONMENT,
            "version": settings.APP_VERSION,
            "time": timezone.localtime().isoformat(),
            "database": {
                "engine": connection.settings_dict["ENGINE"].rsplit(".", 1)[-1],
                "status": database_status,
            },
        }
        return Response(
            payload,
            status=(
                status.HTTP_200_OK
                if database_status == "ok"
                else status.HTTP_503_SERVICE_UNAVAILABLE
            ),
        )


class AuditMixin:
    audit_resource = ""

    def perform_create(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            record_audit(
                self.request,
                action="create",
                resource_type=self.audit_resource,
                resource_id=instance.pk,
                after=instance_snapshot(instance),
            )

    def perform_update(self, serializer):
        with transaction.atomic():
            before = instance_snapshot(serializer.instance)
            instance = serializer.save()
            record_audit(
                self.request,
                action="update",
                resource_type=self.audit_resource,
                resource_id=instance.pk,
                before=before,
                after=instance_snapshot(instance),
            )

    def perform_destroy(self, instance):
        with transaction.atomic():
            before = instance_snapshot(instance)
            resource_id = instance.pk
            super().perform_destroy(instance)
            record_audit(
                self.request,
                action="delete",
                resource_type=self.audit_resource,
                resource_id=resource_id,
                before=before,
            )


def client_response_account(account):
    return AccountSerializer(account).data


class LoginView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        username = str(request.data.get("username", "")).strip()
        password = str(request.data.get("password", ""))
        if not username or not password:
            return Response(
                {"detail": "请输入账号和密码"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        now = timezone.now()
        retry_after = login_rate_limit_retry_after(request, username)
        if retry_after:
            record_audit(
                request,
                action="login_rate_limited",
                resource_type="account",
                detail="登录请求超过速率限制",
                success=False,
            )
            response = Response(
                {"detail": "账号暂时锁定，请稍后再试"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
            response["Retry-After"] = str(retry_after)
            return response

        with transaction.atomic():
            account = (
                Account.objects.select_for_update()
                .filter(username=username)
                .first()
            )
            if account and account.locked_until and account.locked_until > now:
                record_audit(
                    request,
                    action="login_blocked",
                    resource_type="account",
                    resource_id=account.pk,
                    detail="账号处于自动锁定期间",
                    success=False,
                )
                response = Response(
                    {"detail": "账号暂时锁定，请稍后再试"},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )
                response["Retry-After"] = str(
                    max(
                        1,
                        int((account.locked_until - now).total_seconds()),
                    )
                )
                return response

            if account:
                password_matches = account.check_password(password)
            else:
                check_password(password, DUMMY_PASSWORD_HASH)
                password_matches = False
            if not password_matches:
                if account:
                    if (
                        account.failed_login_count
                        and (
                            account.failed_login_window_started_at is None
                            or (
                                now - account.failed_login_window_started_at
                            ).total_seconds()
                            >= max(
                                1,
                                settings.LOGIN_FAILURE_WINDOW_MINUTES,
                            )
                            * 60
                        )
                    ):
                        account.failed_login_count = 0
                    if account.failed_login_count == 0:
                        account.failed_login_window_started_at = now
                    account.failed_login_count += 1
                    update_fields = [
                        "failed_login_count",
                        "failed_login_window_started_at",
                    ]
                    if account.failed_login_count >= settings.LOGIN_MAX_ATTEMPTS:
                        account.locked_until = now + timedelta(
                            minutes=settings.LOGIN_LOCKOUT_MINUTES
                        )
                        account.failed_login_count = 0
                        account.failed_login_window_started_at = None
                        update_fields.append("locked_until")
                    account.save(update_fields=update_fields)
                    record_audit(
                        request,
                        action="login_failed",
                        resource_type="account",
                        resource_id=account.pk,
                        detail="账号或密码错误",
                        success=False,
                    )
                else:
                    record_audit(
                        request,
                        action="login_failed",
                        resource_type="account",
                        detail="未知账号登录失败",
                        success=False,
                    )
                retry_after = record_login_rate_failure(request, username)
                response = Response(
                    {"detail": "账号或密码错误"},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
                if retry_after:
                    response["Retry-After"] = str(retry_after)
                return response

            if account.status != Account.Status.ACTIVE:
                record_audit(
                    request,
                    action="login_rejected",
                    resource_type="account",
                    resource_id=account.pk,
                    detail="账号已停用或锁定",
                    success=False,
                )
                return Response(
                    {"detail": "账号已被停用或锁定，请联系管理员"},
                    status=status.HTTP_403_FORBIDDEN,
                )
            account.last_login_at = now
            account.failed_login_count = 0
            account.failed_login_window_started_at = None
            account.locked_until = None
            password_update_fields = []
            if not account.password_ciphertext:
                account.password_ciphertext = encrypt_password(password)
                password_update_fields.append("password_ciphertext")
            ip = get_client_ip(request)
            if ip:
                account.last_login_ip = ip
            account.save(
                update_fields=[
                    "last_login_at",
                    "last_login_ip",
                    "failed_login_count",
                    "failed_login_window_started_at",
                    "locked_until",
                    *password_update_fields,
                ]
            )
            record_audit(
                request,
                action="login_success",
                resource_type="account",
                resource_id=account.pk,
            )
        clear_login_identity_limit(request, username)
        return Response({
            "token": create_account_token(account),
            "account": client_response_account(account),
        })


class LogoutView(APIView):
    def post(self, request):
        account = request.user
        with transaction.atomic():
            account.token_version += 1
            account.save(update_fields=["token_version"])
            record_audit(
                request,
                action="logout",
                resource_type="account",
                resource_id=account.pk,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(APIView):
    def post(self, request):
        current_password = str(request.data.get("current_password", ""))
        new_password = str(request.data.get("new_password", ""))
        if not current_password or not new_password:
            raise ValidationError({"detail": "请输入当前密码和新密码"})
        if not request.user.check_password(current_password):
            raise ValidationError({"current_password": "当前密码不正确"})
        if current_password == new_password:
            raise ValidationError({"new_password": "新密码不能与当前密码相同"})
        try:
            validate_password(new_password)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": exc.messages})
        with transaction.atomic():
            request.user.set_password(new_password)
            request.user.must_change_password = False
            request.user.save(
                update_fields=[
                    "password",
                    "password_ciphertext",
                    "password_updated_at",
                    "must_change_password",
                    "token_version",
                ]
            )
            record_audit(
                request,
                action="password_change",
                resource_type="account",
                resource_id=request.user.pk,
            )
        return Response({"detail": "密码已修改，请重新登录"})


class MeView(APIView):
    def get(self, request):
        return Response(AccountSerializer(request.user).data)

    def patch(self, request):
        avatar = str(request.data.get("avatar", ""))
        if avatar and not avatar.startswith("data:image/jpeg;base64,"):
            raise ValidationError({"avatar": "头像必须是 JPEG Data URL"})
        if len(avatar) > 400_000:
            raise ValidationError({"avatar": "头像数据过大"})
        with transaction.atomic():
            request.user.avatar = avatar
            request.user.save(update_fields=["avatar"])
            record_audit(
                request,
                action="avatar_update",
                resource_type="account",
                resource_id=request.user.pk,
            )
        return Response(AccountSerializer(request.user).data)


class OrganizationViewSet(AuditMixin, viewsets.ModelViewSet):
    queryset = (
        Organization.objects.select_related("parent", "leader")
        .annotate(_children_count=Count("children", distinct=True))
        .order_by("sort", "id")
    )
    serializer_class = OrganizationSerializer
    pagination_class = StandardPagination
    permission_classes = [IsAuthenticated, ERPActionPermission]
    permission_by_action = {
        "list": "organization.view",
        "retrieve": "organization.view",
        "create": "organization.create",
        "update": "organization.update",
        "partial_update": "organization.update",
        "destroy": "organization.delete",
        "options": "organization.view|department.view|user.view|account.view",
    }
    audit_resource = "organization"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "code"]
    ordering_fields = ["sort", "created_at"]

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.is_system:
            raise ValidationError({"detail": "系统预置组织不可删除"})
        if instance.children.exists():
            raise ValidationError({"detail": "请先处理该组织的下级组织"})
        if instance.departments.exists() or instance.users.exists():
            raise ValidationError({"detail": "组织下仍有部门或用户，请先调整归属"})
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=["get"])
    def options(self, request):
        rows = Organization.objects.order_by("sort", "id").values(
            "id", "name", "code", "parent", "status", "is_system"
        )
        return Response(list(rows))


class DepartmentViewSet(AuditMixin, viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    pagination_class = StandardPagination
    permission_classes = [IsAuthenticated, ERPActionPermission]
    permission_by_action = {
        "list": "department.view",
        "retrieve": "department.view",
        "create": "department.create",
        "update": "department.update",
        "partial_update": "department.update",
        "destroy": "department.delete",
        "options": "department.view|user.view|organization.view",
    }
    audit_resource = "department"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "code"]
    ordering_fields = ["sort", "created_at"]

    def get_queryset(self):
        queryset = Department.objects.select_related(
            "organization", "parent", "leader",
        ).annotate(_member_count=Count("users", distinct=True)).order_by("sort", "id")
        organization = self.request.query_params.get("organization")
        status = self.request.query_params.get("status")
        if organization:
            queryset = queryset.filter(organization_id=organization)
        if status:
            queryset = queryset.filter(status=status)
        return queryset

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.children.exists():
            raise ValidationError({"detail": "请先处理该部门的下级部门"})
        if instance.users.exists():
            raise ValidationError({"detail": "部门下仍有用户，请先调整归属"})
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=["get"])
    def options(self, request):
        queryset = Department.objects.order_by("sort", "id")
        organization = request.query_params.get("organization")
        if organization:
            queryset = queryset.filter(organization_id=organization)
        return Response(
            list(
                queryset.values(
                    "id", "name", "code", "parent", "organization", "status"
                )
            )
        )


class UserViewSet(AuditMixin, viewsets.ModelViewSet):
    serializer_class = UserSerializer
    pagination_class = StandardPagination
    permission_classes = [IsAuthenticated, ERPActionPermission]
    permission_by_action = {
        "list": "user.view",
        "retrieve": "user.view",
        "create": "user.create",
        "update": "user.update",
        "partial_update": "user.update",
        "destroy": "user.delete",
        "options": "user.view|account.view|organization.view|department.view",
    }
    audit_resource = "user"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["employee_no", "name", "mobile", "position"]
    ordering_fields = ["employee_no", "name", "created_at"]

    def get_queryset(self):
        queryset = User.objects.select_related(
            "organization", "department", "account",
        )
        organization = self.request.query_params.get("organization")
        department = self.request.query_params.get("department")
        status = self.request.query_params.get("status")
        if organization:
            queryset = queryset.filter(organization_id=organization)
        if department:
            queryset = queryset.filter(department_id=department)
        if status:
            queryset = queryset.filter(status=status)
        return queryset.order_by("employee_no", "id")

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if hasattr(instance, "account") and instance.account:
            raise ValidationError({"detail": "该用户已绑定登录账号，请先处理账号"})
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=["get"])
    def options(self, request):
        return Response(
            list(
                User.objects.order_by("employee_no").values(
                    "id",
                    "employee_no",
                    "name",
                    "organization",
                    "department",
                )
            )
        )


class RoleViewSet(AuditMixin, viewsets.ModelViewSet):
    queryset = Role.objects.prefetch_related("accounts", "permissions").all()
    serializer_class = RoleSerializer
    pagination_class = StandardPagination
    permission_classes = [IsAuthenticated, ERPActionPermission]
    permission_by_action = {
        "list": "role.view",
        "retrieve": "role.view",
        "create": "role.create",
        "update": "role.update",
        "partial_update": "role.update",
        "destroy": "role.delete",
        "permission_options": "role.view",
        "options": "role.view|account.view",
    }
    audit_resource = "role"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "code", "description"]
    ordering_fields = ["sort", "created_at"]

    @action(detail=False, methods=["get"], url_path="permission-options")
    def permission_options(self, request):
        return Response({
            "groups": permission_groups_payload(),
            "permissions": [
                {"code": code, "label": label}
                for code, label in ERP_PERMISSIONS.items()
            ],
        })

    @action(detail=False, methods=["get"])
    def options(self, request):
        return Response(
            list(
                Role.objects.filter(status="active")
                .order_by("sort", "id")
                .values("id", "name", "code")
            )
        )


class AccountViewSet(AuditMixin, viewsets.ModelViewSet):
    serializer_class = AccountSerializer
    pagination_class = StandardPagination
    permission_classes = [IsAuthenticated, ERPActionPermission]
    permission_by_action = {
        "list": "account.view",
        "retrieve": "account.view",
        "create": "account.create",
        "update": "account.update",
        "partial_update": "account.update",
        "destroy": "account.delete",
        "reveal_password": "account.reveal_password",
        "options": "account.view",
    }
    audit_resource = "account"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["username", "email", "mobile", "user__name", "user__employee_no"]
    ordering_fields = ["created_at", "last_login_at", "username"]

    def get_queryset(self):
        queryset = Account.objects.select_related(
            "user", "user__department", "user__organization",
        ).prefetch_related("roles__permissions")
        status_filter = self.request.query_params.get("status")
        role = self.request.query_params.get("role")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if role:
            queryset = queryset.filter(roles__id=role).distinct()
        return queryset.order_by(
            F("user__name").asc(nulls_last=True),
            "id",
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.is_super_admin and not request.user.is_super_admin:
            raise ValidationError({"detail": "只有超级管理员可以删除超级管理员账号"})
        if instance.is_super_admin and Account.objects.filter(
            is_super_admin=True,
            status=Account.Status.ACTIVE,
        ).count() <= 1:
            raise ValidationError({"detail": "不能删除最后一个启用的超级管理员"})
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="reveal-password")
    def reveal_password(self, request, pk=None):
        account = self.get_object()
        if account.is_super_admin and not request.user.is_super_admin:
            raise ValidationError(
                {"detail": "只有超级管理员可以查看超级管理员密码"}
            )
        if not account.password_ciphertext:
            raise ValidationError(
                {
                    "detail": "该账号的密码是在启用密码查看前设置的，"
                    "无法恢复，请在编辑账号中重新设置密码"
                }
            )
        try:
            password = decrypt_password(account.password_ciphertext)
        except ValueError as exc:
            record_audit(
                request,
                action="password_reveal",
                resource_type="account",
                resource_id=account.pk,
                detail=str(exc),
                success=False,
            )
            raise ValidationError({"detail": str(exc)}) from exc
        record_audit(
            request,
            action="password_reveal",
            resource_type="account",
            resource_id=account.pk,
        )
        response = Response({"password": password})
        response["Cache-Control"] = "no-store"
        return response

    @action(detail=False, methods=["get"])
    def options(self, request):
        return Response(
            list(
                Account.objects.order_by(
                    F("user__name").asc(nulls_last=True),
                    "username",
                ).values(
                    "id", "username", "user_id", "status"
                )
            )
        )


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    pagination_class = StandardPagination
    permission_classes = [IsAuthenticated, AuditViewPermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["actor_username", "action", "resource_type", "resource_id"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        action_name = self.request.query_params.get("action")
        resource_type = self.request.query_params.get("resource_type")
        actor_id = self.request.query_params.get("actor_id")
        if action_name:
            queryset = queryset.filter(action=action_name)
        if resource_type:
            queryset = queryset.filter(resource_type=resource_type)
        if actor_id:
            queryset = queryset.filter(actor_id=actor_id)
        return queryset


class OnlinePreferenceTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = OnlinePreferenceTemplateSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None
    MAX_TEMPLATES_PER_SCOPE = 30

    def get_queryset(self):
        queryset = OnlinePreferenceTemplate.objects.filter(
            account=self.request.user,
        )
        if self.action == "list":
            template_type = str(
                self.request.query_params.get("template_type") or ""
            ).strip()
            table_key = str(
                self.request.query_params.get("table_key") or ""
            ).strip()
            if template_type not in OnlinePreferenceTemplate.TemplateType.values:
                raise ValidationError({"template_type": "不支持的模板类型"})
            if (
                table_key
                not in OnlinePreferenceTemplateSerializer.ALLOWED_TABLE_KEYS
            ):
                raise ValidationError({"table_key": "不支持的表格标识"})
            queryset = queryset.filter(
                template_type=template_type,
                table_key=table_key,
            )
        return queryset

    @staticmethod
    def _lock_account(account):
        Account.objects.select_for_update().get(pk=account.pk)

    def perform_create(self, serializer):
        with transaction.atomic():
            self._lock_account(self.request.user)
            values = serializer.validated_data
            scope = {
                "account": self.request.user,
                "template_type": values["template_type"],
                "table_key": values["table_key"],
            }
            if (
                OnlinePreferenceTemplate.objects.filter(**scope).count()
                >= self.MAX_TEMPLATES_PER_SCOPE
            ):
                raise ValidationError("当前表格最多保存 30 个个人模板")
            if OnlinePreferenceTemplate.objects.filter(
                **scope,
                name__iexact=values["name"],
            ).exists():
                raise ValidationError({"name": "模板名称已存在"})
            serializer.save(account=self.request.user)

    def perform_update(self, serializer):
        with transaction.atomic():
            self._lock_account(self.request.user)
            instance = serializer.instance
            name = serializer.validated_data.get("name", instance.name)
            duplicate = OnlinePreferenceTemplate.objects.filter(
                account=self.request.user,
                template_type=instance.template_type,
                table_key=instance.table_key,
                name__iexact=name,
            ).exclude(pk=instance.pk)
            if duplicate.exists():
                raise ValidationError({"name": "模板名称已存在"})
            serializer.save()

    def perform_destroy(self, instance):
        with transaction.atomic():
            self._lock_account(self.request.user)
            instance.delete()
