import socket
import ipaddress
import urllib.parse
from typing import Optional
from fastapi import HTTPException, status
import httpx

ALLOWED_SCHEMES = {"http", "https"}

# Blocked hostnames specifically associated with cloud metadata or internal services
BLOCKED_HOSTNAMES = {
    "localhost",
    "metadata.google.internal",
    "169.254.169.254",
    "instance-data",
}

# Blocked IP networks (IPv4 and IPv6)
BLOCKED_NETWORKS = [
    ipaddress.ip_network("0.0.0.0/8"),          # Current network (only valid as source address)
    ipaddress.ip_network("10.0.0.0/8"),         # Private RFC1918
    ipaddress.ip_network("100.64.0.0/10"),      # Shared Address Space (Carrier-Grade NAT)
    ipaddress.ip_network("127.0.0.0/8"),        # Loopback
    ipaddress.ip_network("169.254.0.0/16"),     # Link-Local (including cloud metadata 169.254.169.254)
    ipaddress.ip_network("172.16.0.0/12"),      # Private RFC1918
    ipaddress.ip_network("192.0.0.0/24"),       # IETF Protocol Assignments
    ipaddress.ip_network("192.0.2.0/24"),       # TEST-NET-1 (documentation)
    ipaddress.ip_network("192.88.99.0/24"),     # 6to4 Relay Anycast
    ipaddress.ip_network("192.168.0.0/16"),     # Private RFC1918
    ipaddress.ip_network("198.18.0.0/15"),      # Network Interconnect Device Benchmark
    ipaddress.ip_network("198.51.100.0/24"),    # TEST-NET-2 (documentation)
    ipaddress.ip_network("203.0.113.0/24"),     # TEST-NET-3 (documentation)
    ipaddress.ip_network("224.0.0.0/4"),        # Multicast
    ipaddress.ip_network("240.0.0.0/4"),        # Reserved for Future Use
    ipaddress.ip_network("255.255.255.255/32"), # Broadcast
    # IPv6
    ipaddress.ip_network("::/128"),             # Unspecified
    ipaddress.ip_network("::1/128"),            # Loopback
    ipaddress.ip_network("::ffff:0:0/96"),      # IPv4-mapped IPv6
    ipaddress.ip_network("64:ff9b::/96"),       # IPv4/IPv6 translation
    ipaddress.ip_network("100::/64"),           # Discard-Only Address Block
    ipaddress.ip_network("2001:db8::/32"),      # Documentation
    ipaddress.ip_network("fc00::/7"),           # Unique Local Address (private)
    ipaddress.ip_network("fe80::/10"),          # Link-Local Unicast
    ipaddress.ip_network("ff00::/8"),           # Multicast
]


def is_ip_blocked(ip_addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Checks if an IP address falls within any blocked network or category."""
    if (
        ip_addr.is_loopback
        or ip_addr.is_private
        or ip_addr.is_link_local
        or ip_addr.is_multicast
        or ip_addr.is_reserved
        or ip_addr.is_unspecified
    ):
        return True

    for network in BLOCKED_NETWORKS:
        if ip_addr in network:
            return True

    return False


def validate_url_safe(url: str) -> str:
    """
    Validates that a URL is safe to monitor and does not target internal services,
    loopback addresses, cloud metadata services, or non-HTTP schemes.
    
    Raises HTTPException(400) if unsafe or malformed.
    Returns the normalized URL string on success.
    """
    if not url or not isinstance(url, str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL is required and must be a valid string.",
        )

    url = url.strip()
    try:
        parsed = urllib.parse.urlsplit(url)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Malformed URL: {e}",
        )

    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Scheme '{parsed.scheme}' is not allowed. Only HTTP and HTTPS are supported.",
        )

    hostname = parsed.hostname
    if not hostname:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL must contain a valid hostname.",
        )

    hostname_lower = hostname.lower().strip("[]")
    if hostname_lower in BLOCKED_HOSTNAMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Access to '{hostname}' is blocked for security reasons.",
        )

    # 1. Check if hostname is directly an IP literal
    try:
        ip = ipaddress.ip_address(hostname_lower)
        if is_ip_blocked(ip):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Access to IP address '{ip}' is blocked (private/reserved address).",
            )
        return url
    except ValueError:
        pass  # It's a DNS domain name, resolve and check all records

    # 2. DNS resolution check (prevents DNS rebinding and private hostnames like *.localhost)
    try:
        addr_info = socket.getaddrinfo(hostname_lower, parsed.port or (443 if parsed.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
        if not addr_info:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Could not resolve host '{hostname}'.",
            )

        for item in addr_info:
            sockaddr = item[4]
            resolved_ip_str = sockaddr[0]
            resolved_ip = ipaddress.ip_address(resolved_ip_str)
            if is_ip_blocked(resolved_ip):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Host '{hostname}' resolved to blocked address '{resolved_ip_str}'.",
                )
    except socket.gaierror:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to resolve host '{hostname}'. Please check that the domain exists.",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"URL validation error: {e}",
        )

    return url


def verify_connection_level_ip(response: httpx.Response) -> Optional[str]:
    """
    Inspects the actual established TCP/TLS socket peer address from the HTTPX response stream.
    Protects against DNS rebinding (Time-of-Check to Time-of-Use / TOCTOU) attacks where a domain
    resolves to a public IP during pre-validation, but re-resolves to a private/reserved address
    during the socket connection.

    Raises HTTPException(400) if the connected peer IP is reserved or private.
    Returns the peer IP string if successfully verified.
    """
    stream = response.extensions.get("network_stream")
    if stream:
        sock = stream.get_extra_info("socket")
        if sock:
            try:
                peer_ip_str = sock.getpeername()[0]
                peer_ip = ipaddress.ip_address(peer_ip_str)
                if is_ip_blocked(peer_ip):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Connection-level SSRF blocked: peer IP '{peer_ip_str}' is reserved/private (DNS rebinding detected).",
                    )
                return peer_ip_str
            except (OSError, ValueError):
                pass
    return None

