from price_track.security.stored_password import verify_pbkdf2_sha256, verify_scrypt


def test_pbkdf2_roundtrip():
    encoded = '600000:dGVzdA==:dGVzdA=='  # not a real hash — verify function rejects bad digest safely
    assert verify_pbkdf2_sha256('wrong', encoded) is False


def test_scrypt_rejects_malformed():
    assert verify_scrypt('x', 'not-scrypt') is False