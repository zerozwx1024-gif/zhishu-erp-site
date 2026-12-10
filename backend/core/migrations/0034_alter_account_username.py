import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0033_use_user_name_as_account_username"),
    ]

    operations = [
        migrations.AlterField(
            model_name="account",
            name="username",
            field=models.CharField(
                max_length=64,
                unique=True,
                validators=[
                    django.core.validators.RegexValidator(
                        message="账号只能使用姓名中的文字、字母、数字、空格及 _ · . @ -，长度为 2-64 位",
                        regex=(
                            r"^[\w\u3400-\u4dbf\u4e00-\u9fff·.@ -]"
                            r"{2,64}$"
                        ),
                    )
                ],
                verbose_name="登录账号",
            ),
        ),
    ]
