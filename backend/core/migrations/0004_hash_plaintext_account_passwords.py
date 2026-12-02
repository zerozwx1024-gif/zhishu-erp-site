from django.contrib.auth.hashers import identify_hasher, make_password
from django.db import migrations
from django.utils import timezone


def hash_plaintext_passwords(apps, schema_editor):
    Account = apps.get_model("core", "Account")
    for account in Account.objects.exclude(password="").iterator():
        try:
            identify_hasher(account.password)
        except ValueError:
            Account.objects.filter(pk=account.pk).update(
                password=make_password(account.password),
                password_updated_at=timezone.now(),
            )


class Migration(migrations.Migration):
    dependencies = [("core", "0003_seed_preset_organization")]

    operations = [
        migrations.RunPython(hash_plaintext_passwords, migrations.RunPython.noop),
    ]
