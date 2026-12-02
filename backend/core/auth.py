import hashlib

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.utils.crypto import constant_time_compare
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied

from .models import Account

TOKEN_SALT = "erp-account-auth"
TOKEN_MAX_AGE = 60 * 60 * 12
PASSWORD_CHANGE_ALLOWED_PATHS = {
    "/api/auth/change-password/",
    "/api/auth/logout/",
    "/api/auth/me/",
}
DUMMY_PASSWORD_HASH = make_password("not-a-real-account-password")


def _password_fingerprint(account):
    return hashlib.sha256(account.password.encode("utf-8")).hexdigest()


def create_account_token(account):
    return signing.dumps(
        {
            "id": account.pk,
            "pwd": _password_fingerprint(account),
            "v": account.token_version,
        },
        salt=TOKEN_SALT,
        compress=True,
    )


def get_client_ip(request):
    if getattr(settings, "TRUST_PROXY_HEADERS", False):
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class AccountTokenAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header or header[0].lower() != b"bearer":
            return None
        if len(header) != 2:
            raise AuthenticationFailed("无效的登录凭证")
        token = header[1].decode("utf-8")
        try:
            payload = signing.loads(token, salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE)
        except signing.BadSignature:
            raise AuthenticationFailed("登录已过期，请重新登录")
        account = Account.objects.filter(pk=payload.get("id")).first()
        if not account or account.status != Account.Status.ACTIVE:
            raise AuthenticationFailed("账号不存在或已被停用")
        if not constant_time_compare(str(payload.get("pwd", "")), _password_fingerprint(account)):
            raise AuthenticationFailed("密码已变更，请重新登录")
        if int(payload.get("v", 0)) != account.token_version:
            raise AuthenticationFailed("登录凭证已失效，请重新登录")
        if (
            account.must_change_password
            and request.path not in PASSWORD_CHANGE_ALLOWED_PATHS
        ):
            raise PermissionDenied("请先修改登录密码")
        return (account, token)
