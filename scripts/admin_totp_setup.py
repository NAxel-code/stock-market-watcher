"""Generate a two-factor secret for the admin sign-in (A2).

Usage:
    python scripts/admin_totp_setup.py admin@example.com

Prints a new base32 secret and an otpauth:// link. Put the secret in backend/.env as
ADMIN_TOTP_SECRET, restart the backend, then add the link (or the secret, typed by hand)
to an authenticator app such as Google Authenticator, 1Password or Authy.
Keep the secret out of git and chat: anyone holding it can produce valid codes.
"""

import base64
import secrets
import sys
from urllib.parse import quote, urlencode

ISSUER = "StockPulse"


def new_secret() -> str:
    """160-bit random secret, base32 without padding, as authenticator apps expect."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def otpauth_uri(secret: str, account: str) -> str:
    label = quote(f"{ISSUER}:{account}")
    query = urlencode({"secret": secret, "issuer": ISSUER, "algorithm": "SHA1", "digits": 6, "period": 30})
    return f"otpauth://totp/{label}?{query}"


def main() -> None:
    account = sys.argv[1] if len(sys.argv) > 1 else "admin"
    secret = new_secret()
    print(f"ADMIN_TOTP_SECRET={secret}")
    print()
    print("Add to your authenticator app with this link (or paste it into a QR generator you trust offline):")
    print(otpauth_uri(secret, account))


if __name__ == "__main__":
    main()
