from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.utils import DatabaseError
from django.test import (
    RequestFactory,
    SimpleTestCase,
    TransactionTestCase,
    override_settings,
)
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .audit import flush_audit_outbox
from .auth import get_client_ip
from .models import (
    Account,
    AuditLog,
    AuditOutboxEvent,
    Department,
    LoginRateLimit,
    Organization,
    Role,
    User,
)
from .pagination import StandardPagination


class HealthApiTests(SimpleTestCase):
    @patch("core.views.check_database")
    def test_health_endpoint_returns_ok(self, check_database):
        response = self.client.get(reverse("core:health"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "ok")
        self.assertEqual(response.data["service"], "zhishu-erp-api")
        self.assertEqual(response.data["database"]["status"], "ok")
        self.assertNotIn("name", response.data["database"])
        check_database.assert_called_once_with()

    @patch(
        "core.views.check_database",
        side_effect=DatabaseError("database unavailable"),
    )
    def test_health_endpoint_reports_database_error(self, cursor):
        response = self.client.get(reverse("core:health"))

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.assertEqual(response.data["status"], "error")
        self.assertEqual(response.data["database"]["status"], "error")


class ClientIpResolutionTests(SimpleTestCase):
    def make_request(self, remote_address, forwarded_for=None):
        extra = {"REMOTE_ADDR": remote_address}
        if forwarded_for is not None:
            extra["HTTP_X_FORWARDED_FOR"] = forwarded_for
        return RequestFactory().get("/", **extra)

    @override_settings(TRUST_PROXY_HEADERS=False)
    def test_forwarded_header_is_ignored_when_proxy_headers_are_disabled(self):
        request = self.make_request("127.0.0.1", "203.0.113.10")
        self.assertEqual(get_client_ip(request), "127.0.0.1")

    @override_settings(
        TRUST_PROXY_HEADERS=True,
        TRUSTED_PROXY_IPS=["127.0.0.1", "::1"],
    )
    def test_trusted_proxy_uses_forwarded_client_address(self):
        request = self.make_request("127.0.0.1", "203.0.113.10")
        self.assertEqual(get_client_ip(request), "203.0.113.10")

    @override_settings(
        TRUST_PROXY_HEADERS=True,
        TRUSTED_PROXY_IPS=["127.0.0.1", "::1"],
    )
    def test_forwarded_chain_uses_rightmost_untrusted_address(self):
        request = self.make_request(
            "127.0.0.1",
            "198.51.100.99, 203.0.113.10",
        )
        self.assertEqual(get_client_ip(request), "203.0.113.10")

    @override_settings(
        TRUST_PROXY_HEADERS=True,
        TRUSTED_PROXY_IPS=["127.0.0.1", "::1"],
    )
    def test_untrusted_peer_cannot_spoof_forwarded_address(self):
        request = self.make_request("198.51.100.20", "203.0.113.10")
        self.assertEqual(get_client_ip(request), "198.51.100.20")

    @override_settings(
        TRUST_PROXY_HEADERS=True,
        TRUSTED_PROXY_IPS=["10.0.0.0/8"],
    )
    def test_trusted_proxy_cidr_is_supported(self):
        request = self.make_request("10.20.30.40", "203.0.113.10")
        self.assertEqual(get_client_ip(request), "203.0.113.10")

    @override_settings(
        TRUST_PROXY_HEADERS=True,
        TRUSTED_PROXY_IPS=["127.0.0.1", "::1"],
    )
    def test_malformed_forwarded_header_falls_back_to_proxy_address(self):
        request = self.make_request("127.0.0.1", "not-an-ip")
        self.assertEqual(get_client_ip(request), "127.0.0.1")


class PaginationTests(SimpleTestCase):
    def test_standard_pagination_supports_online_table_page_sizes(self):
        paginator = StandardPagination()

        self.assertEqual(paginator.max_page_size, 1000)


class RBACApiTests(APITestCase):
    def setUp(self):
        self.super_account = Account.objects.create(
            username="superadmin",
            is_super_admin=True,
        )
        self.super_account.set_password("StrongPass123!")
        self.super_account.save()

        self.viewer = Account.objects.create(username="viewer")
        self.viewer.set_password("StrongPass123!")
        self.viewer.save()
        self.viewer_role = Role.objects.create(name="组织查看", code="ORG_VIEWER")
        self.viewer_role.permissions.add(
            Permission.objects.get(codename="organization.view")
        )
        self.viewer.roles.add(self.viewer_role)

        self.outsider = Account.objects.create(username="outsider")
        self.outsider.set_password("StrongPass123!")
        self.outsider.save()

    def test_unauthenticated_request_is_rejected(self):
        response = self.client.get("/api/organizations/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_account_without_permission_is_rejected(self):
        self.client.force_authenticate(self.outsider)
        response = self.client.get("/api/organizations/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_view_permission_does_not_grant_write_access(self):
        self.client.force_authenticate(self.viewer)
        list_response = self.client.get("/api/organizations/")
        create_response = self.client.post(
            "/api/organizations/",
            {"name": "未授权组织", "code": "NOPE"},
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertIn("results", list_response.data)
        self.assertEqual(
            create_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_non_super_admin_cannot_promote_account(self):
        self.client.force_authenticate(self.viewer)
        response = self.client.patch(
            f"/api/accounts/{self.viewer.pk}/",
            {"is_super_admin": True},
            format="json",
        )
        # The viewer has no account.manage permission, so rejection happens
        # before serializer validation.
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_last_super_admin_cannot_be_deleted(self):
        self.client.force_authenticate(self.super_account)
        response = self.client.delete(f"/api/accounts/{self.super_account.pk}/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_account_update_can_change_password(self):
        self.client.force_authenticate(self.super_account)
        original_token_version = self.viewer.token_version
        response = self.client.patch(
            f"/api/accounts/{self.viewer.pk}/",
            {"password": "AnotherStrong123!"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.viewer.refresh_from_db()
        self.assertTrue(self.viewer.check_password("AnotherStrong123!"))
        self.assertFalse(self.viewer.check_password("StrongPass123!"))
        self.assertFalse(self.viewer.must_change_password)
        self.assertGreater(self.viewer.token_version, original_token_version)

    def test_bound_account_uses_user_name_as_login_username(self):
        employee = User.objects.create(
            employee_no="EMP-9001",
            name="张三",
        )
        self.client.force_authenticate(self.super_account)
        response = self.client.post(
            "/api/accounts/",
            {
                "username": "EMP-9001",
                "password": "StrongPass123!",
                "user": employee.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["username"], "张三")

    def test_bound_account_uses_suffix_for_duplicate_user_name(self):
        first_user = User.objects.create(
            employee_no="EMP-9101",
            name="同名用户",
        )
        second_user = User.objects.create(
            employee_no="EMP-9102",
            name="同名用户",
        )
        self.client.force_authenticate(self.super_account)
        first = self.client.post(
            "/api/accounts/",
            {
                "password": "StrongPass123!",
                "user": first_user.pk,
            },
            format="json",
        )
        second = self.client.post(
            "/api/accounts/",
            {
                "password": "StrongPass123!",
                "user": second_user.pk,
            },
            format="json",
        )

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first.data["username"], "同名用户")
        self.assertEqual(second.data["username"], "同名用户-2")

    def test_authorized_admin_can_reveal_current_password(self):
        self.client.force_authenticate(self.super_account)
        response = self.client.post(
            f"/api/accounts/{self.viewer.pk}/reveal-password/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["password"], "StrongPass123!")
        self.assertEqual(response["Cache-Control"], "no-store")
        flush_audit_outbox()
        self.assertTrue(
            AuditLog.objects.filter(
                action="password_reveal",
                resource_id=str(self.viewer.pk),
                success=True,
            ).exists()
        )

    def test_legacy_password_without_ciphertext_cannot_be_revealed(self):
        self.viewer.password_ciphertext = ""
        self.viewer.save(update_fields=["password_ciphertext"])
        self.client.force_authenticate(self.super_account)
        response = self.client.post(
            f"/api/accounts/{self.viewer.pk}/reveal-password/"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_account_manager_can_edit_non_super_admin(self):
        self.viewer_role.permissions.add(
            Permission.objects.get(codename="account.update"),
            Permission.objects.get(codename="account.view"),
        )
        self.client.force_authenticate(self.viewer)
        response = self.client.patch(
            f"/api/accounts/{self.outsider.pk}/",
            {"email": "viewer@example.com", "is_super_admin": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_role_permissions_can_be_created_and_returned(self):
        self.client.force_authenticate(self.super_account)
        response = self.client.post(
            "/api/roles/",
            {
                "name": "在线查看",
                "code": "ONLINE_VIEW",
                "permission_codes": ["online.view"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["selected_permission_codes"],
            ["online.view"],
        )

    def test_component_action_adds_required_page_and_field_permissions(self):
        self.client.force_authenticate(self.super_account)
        response = self.client.post(
            "/api/roles/",
            {
                "name": "AI Listing 导出",
                "code": "AI_LISTING_EXPORTER",
                "permission_codes": ["online.ai_listing.export"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["selected_permission_codes"],
            [
                "online.ai_listing.export",
                "online.ai_listing.view",
                "online.field.listing",
                "online.view",
            ],
        )

    def test_role_name_and_code_are_normalized_on_create(self):
        self.client.force_authenticate(self.super_account)
        response = self.client.post(
            "/api/roles/",
            {
                "name": "  在线查看  ",
                "code": "online-view",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], "在线查看")
        self.assertEqual(response.data["code"], "ONLINE-VIEW")

    def test_role_code_rejects_invalid_characters(self):
        self.client.force_authenticate(self.super_account)
        response = self.client.post(
            "/api/roles/",
            {
                "name": "无效编码",
                "code": "online@view",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("code", response.data)

    def test_manage_permission_automatically_adds_view_permission(self):
        self.client.force_authenticate(self.super_account)
        response = self.client.post(
            "/api/roles/",
            {
                "name": "组织管理",
                "code": "ORG_MANAGER",
                "permission_codes": ["organization.manage"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["selected_permission_codes"],
            ["organization.manage", "organization.view"],
        )

    def test_permission_options_are_grouped_by_navigation(self):
        self.client.force_authenticate(self.super_account)
        response = self.client.get("/api/roles/permission-options/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["groups"]), 3)
        self.assertEqual(response.data["groups"][0]["label"], "组织管理")
        online_menu = response.data["groups"][1]["menus"][0]
        self.assertEqual(online_menu["label"], "全自动化")
        self.assertEqual(len(online_menu["children"]), 8)
        self.assertEqual(online_menu["children"][0]["label"], "导入记录")
        self.assertEqual(
            online_menu["children"][0]["visibility"],
            "online.import_records.view",
        )
        self.assertIn(
            "online.import",
            [
                action["code"]
                for action in online_menu["children"][0]["actions"]
            ],
        )
        self.assertEqual(online_menu["children"][-1]["label"], "上传视频")

    def test_sensitive_account_columns_require_field_permissions(self):
        self.outsider.email = "private@example.com"
        self.outsider.last_login_ip = "127.0.0.1"
        self.outsider.save(update_fields=["email", "last_login_ip"])
        self.viewer_role.permissions.add(
            Permission.objects.get(codename="account.view")
        )
        self.client.force_authenticate(self.viewer)

        hidden = self.client.get(f"/api/accounts/{self.outsider.pk}/")
        self.assertNotIn("email", hidden.data)
        self.assertNotIn("last_login_ip", hidden.data)

        self.viewer_role.permissions.add(
            Permission.objects.get(codename="account.field.contact"),
            Permission.objects.get(codename="account.field.last_login_ip"),
        )
        visible = self.client.get(f"/api/accounts/{self.outsider.pk}/")
        self.assertEqual(visible.data["email"], "private@example.com")
        self.assertEqual(visible.data["last_login_ip"], "127.0.0.1")


class DataIntegrityTests(APITestCase):
    def setUp(self):
        self.account = Account.objects.create(
            username="root",
            is_super_admin=True,
        )
        self.account.set_password("StrongPass123!")
        self.account.save()
        self.client.force_authenticate(self.account)

    def test_organization_cycle_is_rejected(self):
        first = Organization.objects.create(name="A", code="A")
        second = Organization.objects.create(name="B", code="B", parent=first)

        response = self.client.patch(
            f"/api/organizations/{first.pk}/",
            {"parent": second.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_department_parent_must_belong_to_same_organization(self):
        first = Organization.objects.create(name="A", code="A")
        second = Organization.objects.create(name="B", code="B")
        parent = Department.objects.create(
            organization=first,
            name="A部门",
            code="A-DEPT",
        )

        response = self.client.post(
            "/api/departments/",
            {
                "organization": second.pk,
                "name": "B部门",
                "code": "B-DEPT",
                "parent": parent.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_department_must_match_organization(self):
        first = Organization.objects.create(name="A", code="A")
        second = Organization.objects.create(name="B", code="B")
        department = Department.objects.create(
            organization=first,
            name="A部门",
            code="A-DEPT",
        )

        response = self.client.post(
            "/api/users/",
            {
                "employee_no": "E001",
                "name": "测试用户",
                "organization": second.pk,
                "department": department.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_successful_write_is_audited(self):
        response = self.client.post(
            "/api/organizations/",
            {"name": "审计组织", "code": "AUDIT"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            AuditOutboxEvent.objects.filter(
                action="create",
                resource_type="organization",
                resource_id=str(response.data["id"]),
            ).exists()
        )
        flush_audit_outbox()
        self.assertTrue(
            AuditLog.objects.filter(
                action="create",
                resource_type="organization",
                resource_id=str(response.data["id"]),
            ).exists()
        )

    def test_outbox_delivery_is_idempotent(self):
        response = self.client.post(
            "/api/organizations/",
            {"name": "幂等审计组织", "code": "AUDIT-IDEMPOTENT"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(flush_audit_outbox(), 1)
        self.assertEqual(flush_audit_outbox(), 0)
        self.assertEqual(
            AuditLog.objects.filter(
                source_event_id__isnull=False,
                resource_type="organization",
                resource_id=str(response.data["id"]),
            ).count(),
            1,
        )

    def test_audit_relay_command_delivers_queued_events(self):
        response = self.client.post(
            "/api/organizations/",
            {"name": "命令审计组织", "code": "AUDIT-COMMAND"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        output = StringIO()
        call_command("run_audit_relay", once=True, stdout=output)

        self.assertIn("Delivered 1 events", output.getvalue())
        self.assertTrue(
            AuditLog.objects.filter(
                resource_type="organization",
                resource_id=str(response.data["id"]),
            ).exists()
        )

    @patch(
        "core.models.AuditOutboxEvent.objects.create",
        side_effect=RuntimeError("outbox unavailable"),
    )
    def test_outbox_failure_rolls_back_business_write(self, _create):
        with self.assertRaises(RuntimeError):
            self.client.post(
                "/api/organizations/",
                {"name": "回滚组织", "code": "ROLLBACK"},
                format="json",
            )
        self.assertFalse(
            Organization.objects.filter(code="ROLLBACK").exists()
        )

    def test_audit_log_endpoint_is_readable(self):
        response = self.client.get("/api/audit-logs/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)


class AccountUsernameMigrationTests(TransactionTestCase):
    migrate_from = [("core", "0032_account_reveal_password_permission")]
    migrate_to = [("core", "0034_alter_account_username")]

    def test_bound_accounts_are_migrated_to_unique_user_names(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        HistoricalUser = old_apps.get_model("core", "User")
        HistoricalAccount = old_apps.get_model("core", "Account")
        first_user = HistoricalUser.objects.create(
            employee_no="EMP-001",
            name="张三",
        )
        second_user = HistoricalUser.objects.create(
            employee_no="EMP-002",
            name="张三",
        )
        HistoricalAccount.objects.create(
            username="EMP-001",
            user=first_user,
        )
        HistoricalAccount.objects.create(
            username="EMP-002",
            user=second_user,
        )

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_apps = executor.loader.project_state(self.migrate_to).apps
        migrated_accounts = new_apps.get_model("core", "Account").objects

        self.assertEqual(
            list(
                migrated_accounts.order_by("id").values_list(
                    "username",
                    flat=True,
                )
            ),
            ["张三", "张三-2"],
        )


class AuthenticationTests(APITestCase):
    def setUp(self):
        self.account = Account.objects.create(username="login-user")
        self.account.set_password("StrongPass123!")
        self.account.save()

    def test_login_invalidates_token_after_password_change(self):
        login = self.client.post(
            "/api/auth/login/",
            {"username": "login-user", "password": "StrongPass123!"},
            format="json",
        )
        token = login.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        changed = self.client.post(
            "/api/auth/change-password/",
            {
                "current_password": "StrongPass123!",
                "new_password": "NewStrongPass456!",
            },
            format="json",
        )
        self.assertEqual(changed.status_code, status.HTTP_200_OK)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_repeated_failures_lock_account(self):
        for _ in range(5):
            response = self.client.post(
                "/api/auth/login/",
                {"username": "login-user", "password": "wrong-password"},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        locked = self.client.post(
            "/api/auth/login/",
            {"username": "login-user", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(
            locked.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
        )

    @override_settings(
        TRUST_PROXY_HEADERS=True,
        TRUSTED_PROXY_IPS=["127.0.0.1", "::1"],
    )
    def test_login_records_forwarded_client_ip(self):
        logged_in = self.client.post(
            "/api/auth/login/",
            {"username": "login-user", "password": "StrongPass123!"},
            format="json",
            REMOTE_ADDR="127.0.0.1",
            HTTP_X_FORWARDED_FOR="203.0.113.42",
        )

        self.assertEqual(logged_in.status_code, status.HTTP_200_OK)
        self.account.refresh_from_db()
        self.assertEqual(self.account.last_login_ip, "203.0.113.42")
        audit_event = AuditOutboxEvent.objects.get(
            action="login_success",
            resource_type="account",
            resource_id=str(self.account.pk),
        )
        self.assertEqual(audit_event.ip_address, "203.0.113.42")

    def test_failures_inside_thirty_minute_window_lock_account(self):
        self.account.failed_login_count = 4
        self.account.failed_login_window_started_at = (
            timezone.now() - timedelta(minutes=29)
        )
        self.account.save(
            update_fields=[
                "failed_login_count",
                "failed_login_window_started_at",
            ]
        )

        failed = self.client.post(
            "/api/auth/login/",
            {"username": "login-user", "password": "wrong-password"},
            format="json",
        )

        self.assertEqual(
            failed.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.account.refresh_from_db()
        self.assertIsNotNone(self.account.locked_until)
        self.assertGreater(self.account.locked_until, timezone.now())
        self.assertEqual(self.account.failed_login_count, 0)
        self.assertIsNone(self.account.failed_login_window_started_at)

    def test_failed_login_window_expires_after_thirty_minutes(self):
        self.account.failed_login_count = 4
        self.account.failed_login_window_started_at = (
            timezone.now() - timedelta(minutes=31)
        )
        self.account.save(
            update_fields=[
                "failed_login_count",
                "failed_login_window_started_at",
            ]
        )

        failed = self.client.post(
            "/api/auth/login/",
            {"username": "login-user", "password": "wrong-password"},
            format="json",
        )

        self.assertEqual(
            failed.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.account.refresh_from_db()
        self.assertIsNone(self.account.locked_until)
        self.assertEqual(self.account.failed_login_count, 1)
        self.assertIsNotNone(self.account.failed_login_window_started_at)

    def test_successful_login_clears_failure_window(self):
        self.account.failed_login_count = 4
        self.account.failed_login_window_started_at = (
            timezone.now() - timedelta(minutes=5)
        )
        self.account.save(
            update_fields=[
                "failed_login_count",
                "failed_login_window_started_at",
            ]
        )

        logged_in = self.client.post(
            "/api/auth/login/",
            {"username": "login-user", "password": "StrongPass123!"},
            format="json",
        )

        self.assertEqual(logged_in.status_code, status.HTTP_200_OK)
        self.account.refresh_from_db()
        self.assertIsNone(self.account.locked_until)
        self.assertEqual(self.account.failed_login_count, 0)
        self.assertIsNone(self.account.failed_login_window_started_at)

    @override_settings(
        LOGIN_IP_MAX_ATTEMPTS=2,
        LOGIN_IDENTITY_MAX_ATTEMPTS=100,
        LOGIN_RATE_BLOCK_SECONDS=60,
    )
    def test_unknown_account_failures_are_rate_limited_by_ip(self):
        for _ in range(2):
            response = self.client.post(
                "/api/auth/login/",
                {"username": "unknown-user", "password": "wrong-password"},
                format="json",
            )
            self.assertEqual(
                response.status_code,
                status.HTTP_401_UNAUTHORIZED,
            )

        blocked = self.client.post(
            "/api/auth/login/",
            {"username": "another-unknown", "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(
            blocked.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
        )
        self.assertIn("Retry-After", blocked)
        self.assertTrue(
            LoginRateLimit.objects.filter(scope="ip").exists()
        )
        self.assertFalse(
            LoginRateLimit.objects.filter(key_hash__contains="unknown").exists()
        )

    def test_temporary_password_account_is_blocked_until_password_change(self):
        self.account.must_change_password = True
        self.account.is_super_admin = True
        self.account.save(update_fields=["must_change_password", "is_super_admin"])
        login = self.client.post(
            "/api/auth/login/",
            {"username": "login-user", "password": "StrongPass123!"},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['token']}"
        )

        me = self.client.get("/api/auth/me/")
        blocked = self.client.get("/api/organizations/")
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)
