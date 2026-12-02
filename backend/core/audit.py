from datetime import date, datetime
from decimal import Decimal

from django.db import connection, transaction
from django.db.models import F, Model
from django.utils import timezone

from .auth import get_client_ip


def json_safe(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Model):
        return value.pk
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(item) for item in value]
    return value


def instance_snapshot(instance, exclude=()):
    if instance is None:
        return {}
    fields = {}
    for field in instance._meta.concrete_fields:
        if field.name in exclude or field.name.startswith("password"):
            continue
        fields[field.name] = json_safe(getattr(instance, field.attname))
    if hasattr(instance, "roles"):
        fields["role_ids"] = list(instance.roles.values_list("id", flat=True))
    if hasattr(instance, "permissions"):
        fields["permission_codes"] = list(
            instance.permissions.values_list("codename", flat=True)
        )
    return fields


def record_audit(
    request,
    *,
    action,
    resource_type="",
    resource_id=None,
    before=None,
    after=None,
    detail="",
    success=True,
):
    from .models import AuditOutboxEvent

    user = getattr(request, "user", None)
    actor = user if getattr(user, "is_authenticated", False) else None
    AuditOutboxEvent.objects.create(
        actor_id=getattr(actor, "pk", None),
        actor_username=getattr(actor, "username", ""),
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else "",
        before=json_safe(before or {}),
        after=json_safe(after or {}),
        detail=str(detail or "")[:1000],
        success=success,
        ip_address=get_client_ip(request),
        request_id=getattr(request, "request_id", "") or "",
    )


def flush_audit_outbox(limit=200):
    """Move queued audit events into the append-only audit table."""

    from .models import AuditLog, AuditOutboxEvent

    event_ids = list(
        AuditOutboxEvent.objects.filter(processed_at__isnull=True)
        .order_by("id")
        .values_list("id", flat=True)[:limit]
    )
    flushed = 0
    for event_id in event_ids:
        try:
            with transaction.atomic():
                events = AuditOutboxEvent.objects.filter(
                    pk=event_id,
                    processed_at__isnull=True,
                )
                if connection.vendor == "mysql":
                    events = events.select_for_update(skip_locked=True)
                event = events.first()
                if event is None:
                    continue
                audit_log, created = AuditLog.objects.get_or_create(
                    source_event_id=event.event_id,
                    defaults={
                        "actor_id": event.actor_id,
                        "actor_username": event.actor_username,
                        "action": event.action,
                        "resource_type": event.resource_type,
                        "resource_id": event.resource_id,
                        "before": event.before,
                        "after": event.after,
                        "detail": event.detail,
                        "success": event.success,
                        "ip_address": event.ip_address,
                        "request_id": event.request_id,
                    },
                )
                if created:
                    AuditLog.objects.filter(pk=audit_log.pk).update(
                        created_at=event.created_at,
                    )
                event.processed_at = timezone.now()
                event.last_error = ""
                event.save(update_fields=["processed_at", "last_error"])
                flushed += 1
        except Exception as exc:
            AuditOutboxEvent.objects.filter(pk=event_id).update(
                attempts=F("attempts") + 1,
                last_error=f"{type(exc).__name__}: {exc}"[:1000],
            )
    return flushed


def cleanup_processed_audit_outbox():
    from datetime import timedelta

    from django.conf import settings

    from .models import AuditOutboxEvent

    cutoff = timezone.now() - timedelta(
        days=max(1, settings.AUDIT_OUTBOX_RETENTION_DAYS)
    )
    deleted, _ = AuditOutboxEvent.objects.filter(
        processed_at__isnull=False,
        processed_at__lt=cutoff,
    ).delete()
    return deleted
