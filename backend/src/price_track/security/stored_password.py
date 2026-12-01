"""Verify passwords from dbo.auth_password_credentials (scrypt / legacy pbkdf2-sha256)."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import re
from enum import Enum
from typing import Final

# passlib MCF scrypt: $scrypt$ln=<logN>,r=<r>,p=<p>$<salt_b64>$<digest_b64>
_PASSLIB_SCRYPT_PREFIX = '$scrypt$'
_PASSLIB_PARAMS_RE = re.compile(
    r'^ln=(?P<ln>[1-9]\d*),r=(?P<r>[1-9]\d*),p=(?P<p>[1-9]\d*)$'
)

_SCOT_MAX_MEMORY = 256 * 1024 * 1024
_SCOT_MIN_LN = 1
_SCOT_MAX_LN = 31
_SCOT_MIN_BLOCK = 1
_SCOT_MAX_BLOCK = 256
_SCOT_MIN_PARALLEL = 1
_SCOT_MAX_PARALLEL = 256
_SCOT_MAX_SALT_BYTES = 1024
_SCOT_MIN_DKLEN = 16
_SCOT_MAX_DKLEN = 64

_UNSUPPORTED_STORED_ALGORITHMS: Final[frozenset[str]] = frozenset(
    {'bcrypt', 'argon2id', 'argon2', 'argon2i', 'argon2d'}
)


class PasswordVerificationOutcome(str, Enum):
    OK = 'ok'
    UNSUPPORTED_ALGORITHM = 'unsupported_algorithm'
    MALFORMED_ENCODING = 'malformed_encoding'
    PASSWORD_MISMATCH = 'password_mismatch'


def _b64decode_urlsafe(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def _b64decode_standard_nopad(value: str) -> bytes:
    """Shortened standard base64 (+/) used by passlib b64s."""
    text = value.encode('ascii')
    off = len(text) & 3
    if off == 2:
        text += b'=='
    elif off == 3:
        text += b'='
    elif off == 1:
        raise binascii.Error('invalid base64 length')
    return base64.b64decode(text)


def verify_pbkdf2_sha256(password: str, encoded: str) -> bool:
    try:
        rounds, salt, digest = encoded.split(':', 2)
        rounds = int(rounds)
        if not 200_000 <= rounds <= 1_000_000:
            return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), _b64decode_urlsafe(salt), rounds)
        return hmac.compare_digest(actual, _b64decode_urlsafe(digest))
    except (ValueError, TypeError, binascii.Error):
        return False


def verify_scrypt_werkzeug(password: str, encoded: str) -> bool:
    """Werkzeug-style: scrypt:N:r:p$salt$hash (salt and hash url-safe base64)."""
    try:
        if not encoded.startswith('scrypt:'):
            return False
        head, salt_b64, digest_b64 = encoded.split('$', 2)
        _, n_text, r_text, p_text = head.split(':')
        n, r, p = int(n_text), int(r_text), int(p_text)
        if not (2 <= n <= 2**20 and _SCOT_MIN_BLOCK <= r <= _SCOT_MAX_BLOCK):
            return False
        salt = _b64decode_urlsafe(salt_b64)
        expected = _b64decode_urlsafe(digest_b64)
        actual = hashlib.scrypt(
            password.encode(),
            salt=salt,
            n=n,
            r=r,
            p=p,
            maxmem=_SCOT_MAX_MEMORY,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, binascii.Error, OSError):
        return False


def verify_scrypt_passlib_mcf(password: str, encoded: str) -> bool:
    """
    passlib / modular-crypt scrypt:
    $scrypt$ln=<log2(N)>,r=<r>,p=<p>$<salt_b64>$<digest_b64>
  (standard base64, padding omitted — matches PriceTrack_Dev persona credentials)
    """
    try:
        if not encoded.startswith(_PASSLIB_SCRYPT_PREFIX):
            return False
        rest = encoded[len(_PASSLIB_SCRYPT_PREFIX) :]
        params_part, salt_b64, digest_b64 = rest.split('$', 2)
        match = _PASSLIB_PARAMS_RE.match(params_part)
        if not match:
            return False
        ln = int(match.group('ln'))
        r = int(match.group('r'))
        p = int(match.group('p'))
        if not (_SCOT_MIN_LN <= ln <= _SCOT_MAX_LN):
            return False
        if not (_SCOT_MIN_BLOCK <= r <= _SCOT_MAX_BLOCK):
            return False
        if not (_SCOT_MIN_PARALLEL <= p <= _SCOT_MAX_PARALLEL):
            return False
        n = 1 << ln
        salt = _b64decode_standard_nopad(salt_b64)
        expected = _b64decode_standard_nopad(digest_b64)
        if not salt or len(salt) > _SCOT_MAX_SALT_BYTES:
            return False
        if not (_SCOT_MIN_DKLEN <= len(expected) <= _SCOT_MAX_DKLEN):
            return False
        actual = hashlib.scrypt(
            password.encode(),
            salt=salt,
            n=n,
            r=r,
            p=p,
            maxmem=_SCOT_MAX_MEMORY,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, binascii.Error, OSError):
        return False


def verify_scrypt_local(password: str, encoded: str) -> bool:
    """Verify the original local provisioning format: scrypt$N$r$p$salt$hash."""
    try:
        scheme, n_text, r_text, p_text, salt_b64, digest_b64 = encoded.split('$')
        if scheme != 'scrypt' or (n_text, r_text, p_text) != ('32768', '8', '1'):
            return False
        salt = _b64decode_urlsafe(salt_b64)
        expected = _b64decode_urlsafe(digest_b64)
        if len(salt) != 32 or len(expected) != 32:
            return False
        actual = hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=1,
                                maxmem=_SCOT_MAX_MEMORY, dklen=32)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, binascii.Error, OSError):
        return False


def verify_scrypt(password: str, encoded: str) -> bool:
    """Verify scrypt using any supported stored encoding."""
    if encoded.startswith(_PASSLIB_SCRYPT_PREFIX):
        return verify_scrypt_passlib_mcf(password, encoded)
    if encoded.startswith('scrypt$'):
        return verify_scrypt_local(password, encoded)
    return verify_scrypt_werkzeug(password, encoded)


def hash_storage_format(algorithm: str, encoded: str) -> str:
    """Classify stored hash shape without logging secret material."""
    algo = (algorithm or '').strip().lower()
    text = (encoded or '').strip()
    if not text:
        return 'empty'
    if algo in _UNSUPPORTED_STORED_ALGORITHMS:
        return f'algorithm_column:{algo}'
    if text.startswith(_PASSLIB_SCRYPT_PREFIX):
        return 'passlib_scrypt_mcf'
    if text.startswith('scrypt$'):
        return 'local_scrypt' if text.count('$') == 5 else 'malformed_scrypt'
    if text.startswith('scrypt:'):
        parts = text.split('$')
        return 'werkzeug_scrypt' if len(parts) == 3 else 'malformed_scrypt'
    if text.startswith('$7$'):
        return 'scrypt_unix_crypt_7'
    if text.startswith('$2a$') or text.startswith('$2b$') or text.startswith('$2y$'):
        return 'bcrypt_modular_crypt'
    head = text.split(':', 1)[0]
    if head.isdigit():
        return 'pbkdf2_sha256_triple'
    return 'unknown'


def _passlib_scrypt_shape_valid(encoded: str) -> bool:
    if not encoded.startswith(_PASSLIB_SCRYPT_PREFIX):
        return False
    try:
        params_part, _salt_b64, _digest_b64 = encoded[len(_PASSLIB_SCRYPT_PREFIX) :].split('$', 2)
    except ValueError:
        return False
    return _PASSLIB_PARAMS_RE.match(params_part) is not None


def _verify_scrypt_for_algorithm(password: str, encoded: str) -> bool | None:
    """Try supported scrypt encodings; None if shape is not recognized."""
    text = (encoded or '').strip()
    if text.startswith(_PASSLIB_SCRYPT_PREFIX):
        if not _passlib_scrypt_shape_valid(text):
            return None
        return verify_scrypt_passlib_mcf(password, text)
    if text.startswith('scrypt:') and text.count('$') == 2:
        return verify_scrypt_werkzeug(password, text)
    if text.startswith('scrypt$') and text.count('$') == 5:
        return verify_scrypt_local(password, text)
    return None


def diagnose_stored_password(password: str, algorithm: str, encoded: str) -> PasswordVerificationOutcome:
    algo = (algorithm or '').strip().lower()
    text = (encoded or '').strip()
    if algo in _UNSUPPORTED_STORED_ALGORITHMS:
        return PasswordVerificationOutcome.UNSUPPORTED_ALGORITHM
    if algo == 'scrypt':
        scrypt_result = _verify_scrypt_for_algorithm(password, text)
        if scrypt_result is None:
            return PasswordVerificationOutcome.MALFORMED_ENCODING
        return (
            PasswordVerificationOutcome.OK
            if scrypt_result
            else PasswordVerificationOutcome.PASSWORD_MISMATCH
        )
    if algo in ('pbkdf2_sha256', 'pbkdf2-sha256', 'sha256'):
        if text.count(':') != 2 or not text.split(':', 1)[0].isdigit():
            return PasswordVerificationOutcome.MALFORMED_ENCODING
        return (
            PasswordVerificationOutcome.OK
            if verify_pbkdf2_sha256(password, text)
            else PasswordVerificationOutcome.PASSWORD_MISMATCH
        )
    if text.startswith(_PASSLIB_SCRYPT_PREFIX):
        return (
            PasswordVerificationOutcome.OK
            if verify_scrypt_passlib_mcf(password, text)
            else PasswordVerificationOutcome.PASSWORD_MISMATCH
        )
    if text.startswith('scrypt:'):
        if text.count('$') != 2:
            return PasswordVerificationOutcome.MALFORMED_ENCODING
        return (
            PasswordVerificationOutcome.OK
            if verify_scrypt_werkzeug(password, text)
            else PasswordVerificationOutcome.PASSWORD_MISMATCH
        )
    if ':' in text and text.split(':', 1)[0].isdigit():
        return (
            PasswordVerificationOutcome.OK
            if verify_pbkdf2_sha256(password, text)
            else PasswordVerificationOutcome.PASSWORD_MISMATCH
        )
    if algo:
        return PasswordVerificationOutcome.UNSUPPORTED_ALGORITHM
    return PasswordVerificationOutcome.MALFORMED_ENCODING


def verify_stored_password(password: str, algorithm: str, encoded: str) -> bool:
    return diagnose_stored_password(password, algorithm, encoded) == PasswordVerificationOutcome.OK
