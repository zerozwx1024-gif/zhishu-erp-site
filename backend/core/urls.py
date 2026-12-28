from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AccountViewSet,
    AuditLogViewSet,
    ChangePasswordView,
    DepartmentViewSet,
    HealthView,
    LoginView,
    LogoutView,
    MeView,
    OnlinePreferenceTemplateViewSet,
    OrganizationViewSet,
    RoleViewSet,
    UserViewSet,
)

app_name = "core"

router = DefaultRouter()
router.register("organizations", OrganizationViewSet, basename="organization")
router.register("departments", DepartmentViewSet, basename="department")
router.register("users", UserViewSet, basename="user")
router.register("roles", RoleViewSet, basename="role")
router.register("accounts", AccountViewSet, basename="account")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")
router.register(
    "column-templates",
    OnlinePreferenceTemplateViewSet,
    basename="column-template",
)

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("auth/me/", MeView.as_view(), name="me"),
    path("", include(router.urls)),
]
