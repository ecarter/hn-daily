"""Keep fetches off the local network.

Story links come from strangers, and the build usually runs on a machine inside a private network (a home LAN,
a VPN or a tailnet). Every request the httpx client makes (including each redirect hop) and every page handed to
Chrome must resolve only to public addresses; loopback, private, link-local, carrier-grade NAT (as tailnets use)
and other non-global addresses are refused.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

import httpx


class LocalAddress(httpx.TransportError):
    """Raised for a request whose host resolves to a non-public address."""


def public_host(host: str | None) -> bool:
    if not host:
        return False
    try:
        infos = socket.getaddrinfo(host, None)
    except (OSError, UnicodeError):
        return False
    try:
        return bool(infos) and all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos)
    except ValueError:
        return False


def public_url(url: str | None) -> bool:
    try:
        parts = urlsplit(url or "")
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and public_host(parts.hostname)


def guard(request: httpx.Request) -> None:
    """httpx request hook: refuse anything that does not resolve to public addresses."""
    if not public_host(request.url.host):
        raise LocalAddress(f"refused non-public host {request.url.host}", request=request)
