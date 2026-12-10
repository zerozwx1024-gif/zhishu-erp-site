from django.db import migrations


def _unique_name(used_names, candidate):
    base = " ".join(str(candidate or "").split())[:64]
    if not base:
        return ""
    if base not in used_names:
        return base
    index = 2
    while True:
        suffix = f"-{index}"
        next_name = f"{base[:64 - len(suffix)]}{suffix}"
        if next_name not in used_names:
            return next_name
        index += 1


def use_bound_user_name(apps, schema_editor):
    Account = apps.get_model("core", "Account")
    used_names = set(Account.objects.values_list("username", flat=True))
    for account in Account.objects.select_related("user").filter(
        user__isnull=False
    ).order_by("id"):
        candidate = _unique_name(
            used_names - {account.username},
            account.user.name,
        )
        if not candidate or candidate == account.username:
            continue
        used_names.discard(account.username)
        used_names.add(candidate)
        account.username = candidate
        account.save(update_fields=["username"])


def restore_bound_user_employee_no(apps, schema_editor):
    Account = apps.get_model("core", "Account")
    used_names = set(Account.objects.values_list("username", flat=True))
    for account in Account.objects.select_related("user").filter(
        user__isnull=False
    ).order_by("id"):
        candidate = _unique_name(
            used_names - {account.username},
            account.user.employee_no,
        )
        if not candidate or candidate == account.username:
            continue
        used_names.discard(account.username)
        used_names.add(candidate)
        account.username = candidate
        account.save(update_fields=["username"])


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0032_account_reveal_password_permission"),
    ]

    operations = [
        migrations.RunPython(
            use_bound_user_name,
            restore_bound_user_employee_no,
        ),
    ]
