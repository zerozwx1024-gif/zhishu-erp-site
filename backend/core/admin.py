from django.contrib import admin

from .models import (
    Account,
    AuditLog,
    AuditOutboxEvent,
    Department,
    LoginRateLimit,
    Organization,
    Role,
    TranslationCache,
    User,
)


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_system", "parent", "leader", "status", "sort")
    search_fields = ("name", "code")
    list_filter = ("status", "is_system")

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_system:
            return False
        return super().has_delete_permission(request, obj)

    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset.filter(is_system=False))


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "organization", "parent", "leader", "status", "sort")
    search_fields = ("name", "code")
    list_filter = ("status", "organization")


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("employee_no", "name", "gender", "organization", "department", "position", "status")
    search_fields = ("employee_no", "name", "mobile")
    list_filter = ("status", "organization", "department")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "status", "sort")
    search_fields = ("name", "code")
    list_filter = ("status",)
    filter_horizontal = ("permissions",)


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("username", "user", "status", "is_super_admin", "last_login_at", "created_at")
    search_fields = ("username", "email", "mobile", "user__name")
    list_filter = ("status", "is_super_admin")
    filter_horizontal = ("roles",)
    readonly_fields = (
        "last_login_at",
        "last_login_ip",
        "password_updated_at",
        "token_version",
        "failed_login_count",
        "failed_login_window_started_at",
        "locked_until",
        "created_at",
        "updated_at",
    )


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "actor_username",
        "action",
        "resource_type",
        "resource_id",
        "success",
        "ip_address",
    )
    search_fields = ("actor_username", "action", "resource_type", "resource_id")
    list_filter = ("action", "resource_type", "success")
    readonly_fields = (
        "source_event_id",
        "actor_id",
        "actor_username",
        "action",
        "resource_type",
        "resource_id",
        "before",
        "after",
        "detail",
        "success",
        "ip_address",
        "request_id",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditOutboxEvent)
class AuditOutboxEventAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "actor_username",
        "action",
        "resource_type",
        "attempts",
        "processed_at",
    )
    search_fields = ("actor_username", "action", "resource_type", "resource_id")
    list_filter = ("action", "resource_type", "success")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LoginRateLimit)
class LoginRateLimitAdmin(admin.ModelAdmin):
    list_display = ("scope", "key_hash", "attempts", "blocked_until", "updated_at")
    list_filter = ("scope",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(TranslationCache)
class TranslationCacheAdmin(admin.ModelAdmin):
    list_display = ("cache_key", "last_used_at", "created_at")
    ordering = ("-last_used_at",)

    def has_add_permission(self, request):
        return False
