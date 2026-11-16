from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0004_hash_plaintext_account_passwords")]

    operations = [
        migrations.AddField(
            model_name="account",
            name="password_secret",
            field=models.TextField(blank=True, default="", verbose_name="密码密文"),
        ),
    ]
