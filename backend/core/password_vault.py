import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _fernet() -> Fernet:
    material = (
        settings.PASSWORD_ENCRYPTION_KEY
        or settings.SECRET_KEY
    ).encode("utf-8")
    digest = hashlib.sha256(
        b"zhishu-erp-account-password-v1:" + material
    ).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_password(raw_password: str) -> str:
    return _fernet().encrypt(raw_password.encode("utf-8")).decode("ascii")


def decrypt_password(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeError, ValueError) as exc:
        raise ValueError("密码密文无法解密，请重新设置密码") from exc
