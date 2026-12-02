from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0015_restore_listing_bullet_emoji_rules"),
    ]

    operations = [
        migrations.AddField(
            model_name="account",
            name="password_ciphertext",
            field=models.TextField(blank=True, default="", verbose_name="密码密文"),
        ),
    ]
