"""Fernet (AES-128-CBC + HMAC-SHA256) key handling and text encryption."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken


def generate_fernet_key() -> str:
    """Generate a standard 44-character URL-safe Base64 Fernet key."""
    return Fernet.generate_key().decode("ascii")


def validate_fernet_key(raw_key: str | bytes) -> bytes:
    """Validate and normalize a standard Fernet key to ASCII bytes."""
    if isinstance(raw_key, str):
        cleaned = raw_key.strip()
        try:
            key_bytes = cleaned.encode("ascii")
        except UnicodeEncodeError as exc:
            raise ValueError(
                "المفتاح غير صالح. يجب أن يكون مفتاح Fernet قياسيًا (44 حرفًا بتنسيق Base64)."
            ) from exc
    elif isinstance(raw_key, (bytes, bytearray)):
        key_bytes = bytes(raw_key).strip()
    else:
        raise ValueError("نوع المفتاح غير مدعوم.")

    if len(key_bytes) != 44:
        raise ValueError(
            "المفتاح غير صالح. يجب أن يتكون مفتاح Fernet من 44 حرفًا بالضبط."
        )

    try:
        Fernet(key_bytes)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            "المفتاح غير صالح. تأكد من إدخال مفتاح Fernet صحيح."
        ) from exc

    return key_bytes


def encrypt_text(text: str, raw_key: str | bytes) -> bytes:
    """Encrypt UTF-8 text with Fernet and return URL-safe Base64 token bytes."""
    if not text or not text.strip():
        raise ValueError("النص السري فارغ.")
    key_bytes = validate_fernet_key(raw_key)
    cipher = Fernet(key_bytes)
    return cipher.encrypt(text.encode("utf-8"))


def decrypt_text(token: bytes, raw_key: str | bytes) -> str:
    """Verify HMAC and decrypt a Fernet token back into a UTF-8 string."""
    key_bytes = validate_fernet_key(raw_key)
    cipher = Fernet(key_bytes)
    try:
        plaintext_bytes = cipher.decrypt(token)
        return plaintext_bytes.decode("utf-8")
    except (InvalidToken, UnicodeDecodeError) as exc:
        raise ValueError(
            "فشل فك التشفير: المفتاح غير صحيح أو الصورة تالفة."
        ) from exc
