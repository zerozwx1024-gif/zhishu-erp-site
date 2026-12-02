import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0005_account_password_secret")]

    operations = [
        migrations.RemoveField(
            model_name="account",
            name="password_secret",
        ),
        migrations.AddField(
            model_name="account",
            name="must_change_password",
            field=models.BooleanField(default=False, verbose_name="必须修改密码"),
        ),
        migrations.AddField(
            model_name="account",
            name="token_version",
            field=models.PositiveIntegerField(default=0, verbose_name="凭证版本"),
        ),
        migrations.AddField(
            model_name="account",
            name="avatar",
            field=models.TextField(blank=True, default="", verbose_name="头像"),
        ),
        migrations.AddField(
            model_name="account",
            name="failed_login_count",
            field=models.PositiveIntegerField(
                default=0, verbose_name="连续登录失败次数"
            ),
        ),
        migrations.AddField(
            model_name="account",
            name="locked_until",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="自动锁定截止时间"
            ),
        ),
        migrations.CreateModel(
            name="AuditLog",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "actor_id",
                    models.PositiveBigIntegerField(
                        blank=True, null=True, verbose_name="操作账号 ID"
                    ),
                ),
                (
                    "actor_username",
                    models.CharField(
                        blank=True, max_length=64, verbose_name="操作账号"
                    ),
                ),
                ("action", models.CharField(max_length=80, verbose_name="操作")),
                (
                    "resource_type",
                    models.CharField(
                        blank=True, max_length=80, verbose_name="资源类型"
                    ),
                ),
                (
                    "resource_id",
                    models.CharField(
                        blank=True, max_length=80, verbose_name="资源 ID"
                    ),
                ),
                (
                    "before",
                    models.JSONField(blank=True, default=dict, verbose_name="变更前"),
                ),
                (
                    "after",
                    models.JSONField(blank=True, default=dict, verbose_name="变更后"),
                ),
                (
                    "detail",
                    models.CharField(
                        blank=True, max_length=1000, verbose_name="说明"
                    ),
                ),
                ("success", models.BooleanField(default=True, verbose_name="成功")),
                (
                    "ip_address",
                    models.GenericIPAddressField(
                        blank=True, null=True, verbose_name="IP"
                    ),
                ),
                (
                    "request_id",
                    models.CharField(
                        blank=True, max_length=64, verbose_name="请求 ID"
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True, verbose_name="创建时间"),
                ),
            ],
            options={
                "verbose_name": "审计日志",
                "verbose_name_plural": "审计日志",
                "db_table": "erp_audit_log",
                "ordering": ["-created_at", "-id"],
                "indexes": [
                    models.Index(
                        fields=["actor_id", "created_at"],
                        name="erp_audit_l_actor_i_fb2d80_idx",
                    ),
                    models.Index(
                        fields=["resource_type", "resource_id"],
                        name="erp_audit_l_resourc_72dc83_idx",
                    ),
                    models.Index(
                        fields=["action", "created_at"],
                        name="erp_audit_l_action_46c9cd_idx",
                    ),
                ],
            },
        ),
    ]
