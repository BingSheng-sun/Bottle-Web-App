import hashlib
import hmac
import secrets

def hash_password(password):
    salt = secrets.token_bytes(16)
    password_bytes = password.encode("utf-8")

    digest = hashlib.pbkdf2_hmac(
            "sha256",
            password_bytes,
            salt,
            200_000,
            )

    return f"{salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    salt_hex, digest_hex = stored_hash.split("$")

    salt = bytes.fromhex(salt_hex)
    expected_digest = bytes.fromhex(digest_hex)

    actual_digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            200_000,
            )

    return hmac.compare_digest(actual_digest, expected_digest)
