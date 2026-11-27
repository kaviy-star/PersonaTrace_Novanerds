"""Secrets at rest, target URL validation and HTTP hardening."""
from __future__ import annotations

import base64
import ipaddress
import os
import secrets
import socket
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken

from .config import APP_SECRET_KEY, BLOCK_PRIVATE_URLS, DATA_DIR

_KEY_FILE = DATA_DIR / ".secret.key"
_fernet: Fernet | None = None
SECRET_PREFIX = "enc:"


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        key = APP_SECRET_KEY.encode() if APP_SECRET_KEY else None
        if key is None:
            if _KEY_FILE.exists():
                key = _KEY_FILE.read_bytes().strip()
            else:
                key = Fernet.generate_key()
                _KEY_FILE.write_bytes(key)
                os.chmod(_KEY_FILE, 0o600)
        _fernet = Fernet(key)
    return _fernet


def encrypt(value: str) -> str:
    return SECRET_PREFIX + _get_fernet().encrypt(value.encode()).decode()


def decrypt(value: str | None) -> str | None:
    if not value:
        return value
    if not value.startswith(SECRET_PREFIX):
        return value  # legacy plaintext
    try:
        return _get_fernet().decrypt(value[len(SECRET_PREFIX):].encode()).decode()
    except InvalidToken:
        return None


# ---------------------------------------------------------------- URL safety (SSRF guard)
BLOCKED_HOSTS = {"metadata.google.internal", "metadata", "169.254.169.254", "fd00:ec2::254"}


class UnsafeURL(ValueError):
    pass


def check_target_url(url: str) -> str:
    """Only http(s). Never cloud metadata or link-local. Private ranges only if allowed."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise UnsafeURL("Use an http:// or https:// address.")
    host = p.hostname.lower()
    if host in BLOCKED_HOSTS:
        raise UnsafeURL("That address is blocked for safety.")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        raise UnsafeURL(f"Couldn't find {host}. Check the address.") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
            raise UnsafeURL("That address is blocked for safety.")
        if BLOCK_PRIVATE_URLS and (ip.is_private or ip.is_loopback):
            raise UnsafeURL("Private and local addresses are disabled on this server.")
    return url


def request_blocked(url: str) -> bool:
    """Used by browser contexts to drop requests to metadata endpoints mid-session."""
    host = (urlparse(url).hostname or "").lower()
    if host in BLOCKED_HOSTS:
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_link_local or ip.is_multicast
    except ValueError:
        return False


def check_basic_auth(header: str | None, password: str) -> bool:
    if not header or not header.lower().startswith("basic "):
        return False
    try:
        _, _, pw = base64.b64decode(header[6:]).decode().partition(":")
    except Exception:
        return False
    return secrets.compare_digest(pw, password)


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "SAMEORIGIN",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
