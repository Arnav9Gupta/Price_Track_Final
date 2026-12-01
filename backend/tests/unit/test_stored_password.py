import base64
import hashlib
import os

import pytest

from price_track.policies.local_dev_nine_personas import NINE_DEV_PERSONA_EMAILS
from price_track.security.stored_password import (
    PasswordVerificationOutcome,
    diagnose_stored_password,
    hash_storage_format,
    verify_pbkdf2_sha256,
    verify_scrypt,
    verify_scrypt_passlib_mcf,
    verify_scrypt_local,
    verify_scrypt_werkzeug,
    verify_stored_password,
)


def _b64s_encode(data: bytes) -> str:
    return base64.b64encode(data).decode('ascii').rstrip('=')


def _werkzeug_scrypt(password: str, *, n=16384, r=8, p=1) -> str:
    salt = b'testsalt12345678'
    digest = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=64)
    salt_b64 = base64.urlsafe_b64encode(salt).rstrip(b'=').decode('ascii')
    digest_b64 = base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')
    return f'scrypt:{n}:{r}:{p}${salt_b64}${digest_b64}'


PASSLIB_PERSONA_FIXTURE = (
    '$scrypt$ln=14,r=8,p=1$MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMA$jrYl3bC37wwO6rQLJO8CPvlutDDnkKvSlm2kMQKVJU4'
)


def _passlib_scrypt_mcf(
    password: str,
    *,
    ln=14,
    r=8,
    p=1,
    salt: bytes | None = None,
    salt_size: int = 28,
    dklen: int = 32,
) -> str:
    """Synthetic passlib $scrypt$ hash (matches PriceTrack_Dev credential shape)."""
    salt = salt or os.urandom(salt_size)
    n = 1 << ln
    digest = hashlib.scrypt(
        password.encode(),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=dklen,
        maxmem=256 * 1024 * 1024,
    )
    params = f'ln={ln},r={r},p={p}'
    return f'$scrypt${params}${_b64s_encode(salt)}${_b64s_encode(digest)}'


def test_pbkdf2_roundtrip():
    encoded = '600000:dGVzdA==:dGVzdA=='  # not a real hash — verify function rejects bad digest safely
    assert verify_pbkdf2_sha256('wrong', encoded) is False


def test_scrypt_rejects_malformed():
    assert verify_scrypt('x', 'not-scrypt') is False


def test_scrypt_werkzeug_roundtrip():
    encoded = _werkzeug_scrypt('dev-password')
    assert verify_scrypt_werkzeug('dev-password', encoded) is True
    assert verify_scrypt('dev-password', encoded) is True
    assert verify_stored_password('dev-password', 'scrypt', encoded) is True
    assert hash_storage_format('scrypt', encoded) == 'werkzeug_scrypt'


def test_local_provisioned_scrypt_roundtrip():
    salt = b'0' * 32
    assert len(salt) == 32
    digest = hashlib.scrypt(b'correct-password', salt=salt, n=32768, r=8, p=1,
                            dklen=32, maxmem=256 * 1024 * 1024)
    encode = lambda value: base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')
    stored = f'scrypt$32768$8$1${encode(salt)}${encode(digest)}'
    assert hash_storage_format('scrypt', stored) == 'local_scrypt'
    assert verify_scrypt_local('correct-password', stored)
    assert verify_stored_password('correct-password', 'scrypt', stored)
    assert diagnose_stored_password('wrong-password', 'scrypt', stored) == PasswordVerificationOutcome.PASSWORD_MISMATCH
    assert not verify_stored_password('correct-password', 'scrypt', stored.replace('32768', '1048576'))


def test_passlib_scrypt_mcf_roundtrip_length_like_db():
    encoded = _passlib_scrypt_mcf('persona-password', salt=b'0' * 28)
    assert len(encoded) == 104
    assert encoded == PASSLIB_PERSONA_FIXTURE
    assert hash_storage_format('scrypt', encoded) == 'passlib_scrypt_mcf'
    assert verify_scrypt_passlib_mcf('persona-password', encoded) is True
    assert verify_stored_password('persona-password', 'scrypt', encoded) is True


def test_passlib_scrypt_wrong_password_rejected():
    encoded = _passlib_scrypt_mcf('correct', salt_size=28)
    assert diagnose_stored_password('wrong', 'scrypt', encoded) == PasswordVerificationOutcome.PASSWORD_MISMATCH


def test_passlib_scrypt_malformed_params():
    assert verify_scrypt_passlib_mcf('x', '$scrypt$bad$params$hash') is False
    assert diagnose_stored_password('x', 'scrypt', '$scrypt$bad$a$b') == PasswordVerificationOutcome.MALFORMED_ENCODING


def test_bcrypt_algorithm_unsupported():
    encoded = '$2b$12$abcdefghijklmnopqrstuuABCDEFGHIJKLMNOPQRSTUVWXYZ012'
    assert diagnose_stored_password('x', 'bcrypt', encoded) == PasswordVerificationOutcome.UNSUPPORTED_ALGORITHM
    assert hash_storage_format('bcrypt', encoded) == 'algorithm_column:bcrypt'


def test_scrypt_algorithm_with_bcrypt_body_is_malformed():
    encoded = '$2b$12$abcdefghijklmnopqrstuuABCDEFGHIJKLMNOPQRSTUVWXYZ012'
    assert diagnose_stored_password('x', 'scrypt', encoded) == PasswordVerificationOutcome.MALFORMED_ENCODING


def test_password_mismatch_reports_without_leaking():
    encoded = _werkzeug_scrypt('right-password')
    assert diagnose_stored_password('wrong-password', 'scrypt', encoded) == PasswordVerificationOutcome.PASSWORD_MISMATCH


@pytest.mark.parametrize('email', sorted(NINE_DEV_PERSONA_EMAILS))
def test_nine_persona_passlib_scrypt_fixtures(email: str):
    password = f'{email.split("@")[0]}-local-dev'
    encoded = _passlib_scrypt_mcf(password, salt_size=28)
    assert verify_stored_password(password, 'scrypt', encoded) is True
    assert verify_stored_password('not-the-password', 'scrypt', encoded) is False
