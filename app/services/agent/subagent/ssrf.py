"""SSRF allow/deny for subagent `fetch_url` (LAN stand: no loopback/private)."""

from __future__ import annotations

import logging
import socket
from functools import lru_cache
from ipaddress import (
    IPv4Address,
    IPv4Network,
    IPv6Address,
    IPv6Network,
    ip_address,
    ip_network,
)
from urllib.parse import urlparse

from app.config import settings
from app.security.trusted_internal import host_from_url

logger = logging.getLogger(__name__)

# Private, loopback, link-local, CGNAT, multicast — не для fetch_url.
_BLOCKED_NETWORKS: tuple[IPv4Network | IPv6Network, ...] = (
    ip_network("0.0.0.0/8"),
    ip_network("10.0.0.0/8"),
    ip_network("100.64.0.0/10"),
    ip_network("127.0.0.0/8"),
    ip_network("169.254.0.0/16"),
    ip_network("172.16.0.0/12"),
    ip_network("192.168.0.0/16"),
    ip_network("198.18.0.0/15"),
    ip_network("224.0.0.0/4"),
    ip_network("240.0.0.0/4"),
    ip_network("::1/128"),
    ip_network("::/128"),
    ip_network("fc00::/7"),
    ip_network("fe80::/10"),
    ip_network("ff00::/8"),
)

_BLOCKED_HOSTNAMES: frozenset[str] = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
    }
)


class FetchUrlDenied(Exception):
    """URL rejected by SSRF / scheme policy."""

    def __init__(self, reason: str, *, detail: str | None = None) -> None:
        self.reason = reason
        self.detail = detail
        msg = reason if not detail else f"{reason}: {detail}"
        super().__init__(msg)


def _normalize_ip(addr: IPv4Address | IPv6Address) -> IPv4Address | IPv6Address:
    if isinstance(addr, IPv6Address) and addr.ipv4_mapped is not None:
        return addr.ipv4_mapped
    return addr


def is_blocked_ip(addr: IPv4Address | IPv6Address | str) -> bool:
    """True if address is loopback / private / link-local / CGNAT / multicast."""
    try:
        ip = _normalize_ip(ip_address(str(addr)))
    except ValueError:
        return True
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        return True
    if ip.is_private:
        return True
    for net in _BLOCKED_NETWORKS:
        if ip in net:
            return True
    return False


def blocked_config_hosts() -> frozenset[str]:
    """Hostnames/IPs from integration URLs and TRUSTED_INTERNAL_IPS."""
    hosts: set[str] = set()
    for raw in (
        settings.llm_base_url,
        settings.sd_webui_url,
        settings.public_base_url,
        settings.public_base_url_vpn,
    ):
        host = host_from_url(raw)
        if host:
            hosts.add(host.lower())
    for raw in (settings.trusted_internal_ips or "").split(","):
        token = raw.strip().lower()
        if token:
            hosts.add(token)
    return frozenset(hosts)


@lru_cache(maxsize=256)
def resolve_host_ips(host: str) -> frozenset[str]:
    """Resolve hostname to IP strings; empty if DNS fails."""
    h = (host or "").strip().lower()
    if not h:
        return frozenset()
    try:
        return frozenset({str(ip_address(h))})
    except ValueError:
        pass
    ips: set[str] = set()
    try:
        for res in socket.getaddrinfo(h, None, type=socket.SOCK_STREAM):
            ips.add(str(ip_address(res[4][0])))
    except OSError as exc:
        logger.debug("ssrf: resolve failed for %s: %s", h, exc)
        return frozenset()
    return frozenset(ips)


def clear_ssrf_caches() -> None:
    """Drop DNS cache (tests)."""
    resolve_host_ips.cache_clear()


def check_fetch_url_allowed(url: str) -> str:
    """
    Validate URL for fetch_url.

    Returns normalized URL string.
    Raises FetchUrlDenied on scheme/SSRF violations.
    """
    raw = (url or "").strip()
    if not raw:
        raise FetchUrlDenied("invalid_url", detail="empty")

    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise FetchUrlDenied("invalid_scheme", detail=scheme or "missing")

    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise FetchUrlDenied("invalid_url", detail="missing_host")

    if host in _BLOCKED_HOSTNAMES:
        raise FetchUrlDenied("ssrf_denied", detail="blocked_hostname")

    if host in blocked_config_hosts():
        raise FetchUrlDenied("ssrf_denied", detail="config_host")

    # Literal IP in hostname
    try:
        literal = ip_address(host)
    except ValueError:
        literal = None
    if literal is not None and is_blocked_ip(literal):
        raise FetchUrlDenied("ssrf_denied", detail="blocked_ip")

    ips = resolve_host_ips(host)
    if not ips:
        raise FetchUrlDenied("ssrf_denied", detail="unresolved_host")
    for ip_str in ips:
        if is_blocked_ip(ip_str):
            raise FetchUrlDenied("ssrf_denied", detail=f"blocked_ip:{ip_str}")
        if ip_str in blocked_config_hosts():
            raise FetchUrlDenied("ssrf_denied", detail="config_host")

    return raw


def is_fetch_url_allowed(url: str) -> bool:
    """True if fetch_url may request this URL."""
    try:
        check_fetch_url_allowed(url)
        return True
    except FetchUrlDenied:
        return False
