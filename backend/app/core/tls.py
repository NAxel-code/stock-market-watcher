"""One TLS context for every outgoing HTTP call."""

import ssl
from functools import lru_cache

import httpx


@lru_cache(maxsize=1)
def shared_tls_context() -> ssl.SSLContext:
    """The default verifying context, built once: each `httpx.Client()` without it reads the whole CA bundle again."""
    return httpx.create_ssl_context()
