"""Verify passwords from dbo.auth_password_credentials (scrypt / legacy pbkdf2-sha256)."""
import base64
import binascii
import hashlib
import hmac


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def verify_pbkdf2_sha256(password: str, encoded: str) -> bool:
    try:
        rounds, salt, digest = encoded.split(':', 2)
        rounds = int(rounds)
        if not 200_000 <= rounds <= 1_000_000:
            return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), _b64decode(salt), rounds)
        return hmac.compare_digest(actual, _b64decode(digest))
    except (ValueError, TypeError, binascii.Error):
        return False


def verify_scrypt(password: str, encoded: str) -> bool:
    """Werkzeug-style: scrypt:N:r:p$salt$hash (salt and hash base64)."""
    try:
        if not encoded.startswith('scrypt:'):
            return False
        head, salt_b64, digest_b64 = encoded.split('$', 2)
        _, n_text, r_text, p_text = head.split(':')
        n, r, p = int(n_text), int(r_text), int(p_text)
        salt = _b64decode(salt_b64)
        expected = _b64decode(digest_b64)
        actual = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=256 * 1024 * 1024, dklen=len(expected))
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, binascii.Error, OSError):
        return False


def verify_stored_password(password: str, algorithm: str, encoded: str) -> bool:
    algo = (algorithm or '').strip().lower()
    if algo == 'scrypt':
        return verify_scrypt(password, encoded)
    if algo in ('pbkdf2_sha256', 'pbkdf2-sha256', 'sha256'):
        return verify_pbkdf2_sha256(password, encoded)
    if encoded.startswith('scrypt:'):
        return verify_scrypt(password, encoded)
    if ':' in encoded and encoded.split(':', 1)[0].isdigit():
        return verify_pbkdf2_sha256(password, encoded)
    return False