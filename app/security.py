"""Passwords and login sessions (R5), using only Python's standard library.

- Passwords are stored as PBKDF2-SHA256 hashes with a random salt (OWASP, 2023), so a stolen
  database does not reveal them.
- A login gives a random session token; the database keeps only its SHA-256 hash.
"""
import hashlib
import hmac
import os
import secrets

# OWASP Password Storage Cheat Sheet recommends 600,000 for PBKDF2-SHA256.
# The tests lower it (through the environment) only so they run quickly.
ITERATIONS = int(os.environ.get("SMARTVITALS_PBKDF2_ITERATIONS", 600_000))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
    return hmac.compare_digest(digest.hex(), digest_hex)   # constant time: no timing clues


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def same_secret(given: str, expected: str) -> bool:
    return bool(expected) and hmac.compare_digest(given.encode(), expected.encode())
