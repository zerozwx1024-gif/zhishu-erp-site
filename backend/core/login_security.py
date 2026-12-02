import hashlib
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .auth import get_client_ip
from .models import LoginRateLimit


def _hash_key(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def _scope_keys(request, username):
    ip_address = get_client_ip(request) or "unknown"
    normalized_username = str(username or "").strip().casefold()
    return (
        (
            "ip",
            _hash_key(ip_address),
            max(1, settings.LOGIN_IP_MAX_ATTEMPTS),
            max(1, settings.LOGIN_IP_WINDOW_SECONDS),
        ),
        (
            "identity",
            _hash_key(f"{ip_address}\0{normalized_username}"),
            max(1, settings.LOGIN_IDENTITY_MAX_ATTEMPTS),
            max(1, settings.LOGIN_IDENTITY_WINDOW_SECONDS),
        ),
    )


def login_rate_limit_retry_after(request, username):
    now = timezone.now()
    retry_after = 0
    for scope, key_hash, _limit, _window in _scope_keys(request, username):
        row = LoginRateLimit.objects.filter(
            scope=scope,
            key_hash=key_hash,
        ).first()
        if row and row.blocked_until and row.blocked_until > now:
            retry_after = max(
                retry_after,
                int((row.blocked_until - now).total_seconds()) + 1,
            )
    return retry_after


def record_login_rate_failure(request, username):
    now = timezone.now()
    retry_after = 0
    with transaction.atomic():
        for scope, key_hash, limit, window_seconds in _scope_keys(
            request,
            username,
        ):
            try:
                row, _created = (
                    LoginRateLimit.objects.select_for_update().get_or_create(
                        scope=scope,
                        key_hash=key_hash,
                        defaults={"window_started_at": now},
                    )
                )
            except IntegrityError:
                row = LoginRateLimit.objects.select_for_update().get(
                    scope=scope,
                    key_hash=key_hash,
                )
            if row.blocked_until and row.blocked_until > now:
                retry_after = max(
                    retry_after,
                    int((row.blocked_until - now).total_seconds()) + 1,
                )
                continue
            if (
                row.blocked_until
                or (now - row.window_started_at).total_seconds()
                >= window_seconds
            ):
                row.attempts = 0
                row.window_started_at = now
                row.blocked_until = None
            row.attempts += 1
            if row.attempts >= limit:
                row.blocked_until = now + timedelta(
                    seconds=max(1, settings.LOGIN_RATE_BLOCK_SECONDS)
                )
                row.attempts = 0
                retry_after = max(
                    retry_after,
                    max(1, settings.LOGIN_RATE_BLOCK_SECONDS),
                )
            row.save()
    return retry_after


def clear_login_identity_limit(request, username):
    _scope, key_hash, _limit, _window = _scope_keys(request, username)[1]
    LoginRateLimit.objects.filter(
        scope="identity",
        key_hash=key_hash,
    ).delete()


def cleanup_login_rate_limits():
    cutoff = timezone.now() - timedelta(
        days=max(1, settings.LOGIN_RATE_LIMIT_RETENTION_DAYS)
    )
    deleted, _ = LoginRateLimit.objects.filter(updated_at__lt=cutoff).delete()
    return deleted
