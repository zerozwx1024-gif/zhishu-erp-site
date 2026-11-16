import getpass
import os

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.password_validation import validate_password

from core.models import Account


class Command(BaseCommand):
    help = "创建新的 ERP 超级管理员账号"

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--password", default="")

    def handle(self, *args, **options):
        username = options["username"].strip()
        password = options["password"] or os.getenv("ERP_ADMIN_PASSWORD", "")
        if not password:
            password = getpass.getpass("超级管理员密码：")
        if Account.objects.filter(username=username).exists():
            raise CommandError("该登录账号已存在")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError("；".join(exc.messages)) from exc

        account = Account(username=username, is_super_admin=True)
        account.set_password(password)
        account.must_change_password = True
        account.save()
        self.stdout.write(
            self.style.SUCCESS(
                f"已创建超级管理员 {username}，首次登录后必须修改密码。"
            )
        )
