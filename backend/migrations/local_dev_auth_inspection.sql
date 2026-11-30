/*
  Read-only diagnostics for Live Mode multi-account login (PriceTrack_Dev).
  Run in SSMS on the same SQL Server instance FastAPI uses (check SQL_SERVER_HOST in backend/.env).

  Backend verifier (stored_password.py) supports:
    - password_algorithm = scrypt AND passlib MCF: $scrypt$ln=<logN>,r=<r>,p=<p>$<salt_b64>$<digest_b64>
    - password_algorithm = scrypt AND werkzeug: scrypt:N:r:p$<salt_b64>$<digest_b64>
    - password_algorithm = pbkdf2_sha256 (or pbkdf2-sha256 / sha256) AND rounds:salt_b64:digest_b64
  DB CHECK constraint also allows bcrypt and argon2id — the FastAPI login path does NOT verify those.
*/

SET NOCOUNT ON;
USE PriceTrack_Dev;

PRINT '=== Active auth users on roster domains (@example.com) ===';
SELECT
    u.id,
    u.email,
    u.status,
    u.display_name,
    CASE WHEN c.user_id IS NULL THEN 0 ELSE 1 END AS has_credential_row
FROM dbo.auth_users AS u
LEFT JOIN dbo.auth_password_credentials AS c ON c.user_id = u.id
WHERE LOWER(u.email) LIKE '%@example.com'
ORDER BY u.email;

PRINT '=== Aarav Rao (expected aarav.rao@example.com) ===';
SELECT
    u.id,
    u.email,
    LOWER(u.email) AS email_lower,
    u.status,
    c.password_algorithm,
    LEN(c.password_hash) AS password_hash_length,
    CASE
        WHEN c.password_hash IS NULL THEN 'missing'
        WHEN c.password_hash LIKE '$scrypt$%' THEN 'passlib_scrypt_mcf'
        WHEN c.password_hash LIKE 'scrypt:%' AND c.password_hash NOT LIKE '%$%$%' THEN 'scrypt_prefix_not_werkzeug'
        WHEN c.password_hash LIKE 'scrypt:%' AND LEN(c.password_hash) - LEN(REPLACE(c.password_hash, '$', '')) = 2 THEN 'werkzeug_scrypt'
        WHEN c.password_hash LIKE '$2a$%' OR c.password_hash LIKE '$2b$%' OR c.password_hash LIKE '$2y$%' THEN 'bcrypt_modular_crypt'
        WHEN c.password_hash LIKE '$argon2%' THEN 'argon2_modular_crypt'
        WHEN LEFT(c.password_hash, 1) BETWEEN '0' AND '9' AND c.password_hash LIKE '%:%:%' THEN 'pbkdf2_triple'
        ELSE 'other_shape'
    END AS hash_shape,
    CASE
        WHEN c.password_algorithm IN ('bcrypt', 'argon2id') THEN 'unsupported_by_fastapi_login'
        WHEN c.password_algorithm = 'scrypt' AND c.password_hash LIKE '$scrypt$%' THEN 'verifier_may_accept'
        WHEN c.password_algorithm = 'scrypt' AND c.password_hash NOT LIKE 'scrypt:%' AND c.password_hash NOT LIKE '$scrypt$%' THEN 'algorithm_scrypt_shape_mismatch'
        WHEN c.password_algorithm = 'scrypt' AND c.password_hash LIKE 'scrypt:%' AND LEN(c.password_hash) - LEN(REPLACE(c.password_hash, '$', '')) <> 2 THEN 'malformed_werkzeug_scrypt'
        WHEN c.password_algorithm IN ('pbkdf2_sha256', 'pbkdf2-sha256', 'sha256')
             AND (c.password_hash NOT LIKE '%:%:%' OR LEFT(c.password_hash, 1) NOT BETWEEN '0' AND '9') THEN 'malformed_pbkdf2'
        ELSE 'verifier_may_accept'
    END AS fastapi_compat_hint
FROM dbo.auth_users AS u
LEFT JOIN dbo.auth_password_credentials AS c ON c.user_id = u.id
WHERE u.display_name = N'Aarav Rao'
   OR LOWER(u.email) IN (N'aarav.rao@example.com', N'aarav@example.com');

PRINT '=== Credential algorithm distribution (all users) ===';
SELECT
    c.password_algorithm,
    COUNT(*) AS row_count,
    SUM(CASE WHEN c.password_hash LIKE '$scrypt$%' THEN 1 ELSE 0 END) AS passlib_scrypt_shape,
    SUM(CASE WHEN c.password_hash LIKE 'scrypt:%' THEN 1 ELSE 0 END) AS werkzeug_scrypt_shape,
    SUM(CASE WHEN c.password_hash LIKE '$2%' THEN 1 ELSE 0 END) AS bcrypt_shape,
    SUM(CASE WHEN c.password_hash LIKE '$argon2%' THEN 1 ELSE 0 END) AS argon2_shape,
    SUM(CASE WHEN LEFT(c.password_hash, 1) BETWEEN '0' AND '9' THEN 1 ELSE 0 END) AS pbkdf2_like_shape
FROM dbo.auth_password_credentials AS c
GROUP BY c.password_algorithm
ORDER BY c.password_algorithm;

PRINT '=== Users missing credential rows (active only) ===';
SELECT u.id, u.email, u.status
FROM dbo.auth_users AS u
LEFT JOIN dbo.auth_password_credentials AS c ON c.user_id = u.id
WHERE u.status = N'active' AND c.user_id IS NULL
ORDER BY u.email;