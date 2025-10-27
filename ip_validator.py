#!/usr/bin/env python3
"""
IP Address Validation and Normalization Module

This module validates and normalizes IP addresses (IPv4) to prepare clean data for IPAM systems.

Key features:
1. Validate IPv4 address format
2. Normalize IPv4 addresses (remove leading zeros, standardize format)
3. Detect IPv6 addresses (mark as non-IPv4)
4. Generate subnet_cidr and reverse_ptr
5. Classify IP address types (private, public, loopback, etc.)
"""

import re
from typing import Tuple, Optional


def ipv4_validate_and_normalize(ip_str: str) -> Tuple[bool, Optional[str], str]:
    """
    Validate and normalize IPv4 address

    Args:
        ip_str: Raw IP address string

    Returns:
        Tuple[bool, Optional[str], str]:
            - bool: Whether it's a valid IPv4
            - Optional[str]: Normalized IP (if valid)
            - str: Status code/error reason

    Examples:
        >>> ipv4_validate_and_normalize("192.168.010.005")
        (True, "192.168.10.5", "ok")

        >>> ipv4_validate_and_normalize("10.0.1.300")
        (False, None, "octet_out_of_range")

        >>> ipv4_validate_and_normalize("fe80::1")
        (False, None, "ipv6_detected")
    """

    # Handle None and empty values
    if ip_str is None or ip_str == "":
        return (False, None, "missing")

    # Convert to string and strip whitespace
    s = str(ip_str).strip()

    # Handle special marker values
    if s.upper() in ["N/A", "NULL", "NONE", ""]:
        return (False, None, "missing")

    # Detect IPv6 addresses (contains colon)
    # IPv6 examples: fe80::1, 2001:db8::1, fe80::1%eth0
    if ":" in s:
        return (False, None, "ipv6_detected")

    # Split into four parts (IPv4 must be dotted-decimal)
    parts = s.split(".")

    # IPv4 must have exactly 4 parts
    if len(parts) != 4:
        return (False, None, "wrong_part_count")

    # Validate each part (octet)
    canonical_parts = []
    for i, part in enumerate(parts):
        # Empty part
        if part == "":
            return (False, None, "empty_octet")

        # Detect non-numeric characters or negative numbers
        # Note: Both "-1" and "abc" should be rejected
        if not part.lstrip("+").replace("-", "").isdigit():
            return (False, None, "non_numeric")

        if part.startswith("-"):
            return (False, None, "negative_octet")

        # Try to convert to integer (decimal)
        try:
            # int(part, 10) automatically handles leading zeros
            # "010" -> 10, "005" -> 5
            value = int(part, 10)
        except ValueError:
            return (False, None, "non_decimal_format")

        # IPv4 octets must be in 0-255 range
        if value < 0 or value > 255:
            return (False, None, "octet_out_of_range")

        # Normalize: remove leading zeros, convert to standard string
        # value is already an int, converting back to str gives normalized form
        canonical_parts.append(str(value))

    # Combine into normalized IP address
    canonical = ".".join(canonical_parts)

    return (True, canonical, "ok")


def classify_ipv4_type(ip: str) -> str:
    """
    Classify IPv4 address type

    This function classifies IP addresses according to RFC standards for:
    - Security policy (private IPs should not route to public internet)
    - Subnet inference (private networks may need different subnet masks)
    - Anomaly detection (loopback addresses should not appear on production network devices)

    Args:
        ip: Normalized IPv4 address

    Returns:
        str: IP type classification

    Classifications:
        - private_rfc1918: 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16
        - link_local_apipa: 169.254.0.0/16 (Automatic Private IP Addressing)
        - loopback: 127.0.0.0/8
        - broadcast_or_network: .0 or .255 (possible network or broadcast address)
        - public_or_other: Other (public IP or other special purpose)
    """
    octets = list(map(int, ip.split(".")))

    # RFC 1918 private addresses
    # 10.0.0.0 - 10.255.255.255
    if octets[0] == 10:
        return "private_rfc1918"

    # 172.16.0.0 - 172.31.255.255
    if octets[0] == 172 and 16 <= octets[1] <= 31:
        return "private_rfc1918"

    # 192.168.0.0 - 192.168.255.255
    if octets[0] == 192 and octets[1] == 168:
        return "private_rfc1918"

    # 169.254.0.0/16 - APIPA (Automatic Private IP Addressing)
    # Windows automatically assigns addresses in this range when DHCP fails
    if octets[0] == 169 and octets[1] == 254:
        return "link_local_apipa"

    # 127.0.0.0/8 - Loopback
    if octets[0] == 127:
        return "loopback"

    # Detect possible network or broadcast addresses
    # Examples: 192.168.1.0 (network address) or 192.168.1.255 (broadcast address)
    if octets[3] == 0 or octets[3] == 255:
        return "broadcast_or_network"

    return "public_or_other"


def generate_subnet_cidr(ip: str) -> str:
    """
    Generate default subnet CIDR notation

    This is a heuristic approach:
    - Private networks default to /24 (Class C network)
    - Other cases are not inferred (need more context)

    Args:
        ip: Normalized IPv4 address

    Returns:
        str: Subnet in CIDR format (e.g., "192.168.1.0/24") or empty string
    """
    ip_type = classify_ipv4_type(ip)

    if ip_type == "private_rfc1918":
        # For private networks, assume /24 subnet
        # Example: 192.168.10.5 -> 192.168.10.0/24
        octets = ip.split(".")
        network_addr = f"{octets[0]}.{octets[1]}.{octets[2]}.0/24"
        return network_addr

    # Other IP types don't auto-infer subnet (need network topology info)
    return ""


def generate_reverse_ptr(ip: str) -> str:
    """
    Generate reverse DNS pointer record (PTR) domain name

    PTR records are used for reverse DNS lookups (IP to domain name), format:
    Reversed IP address + ".in-addr.arpa"

    Args:
        ip: Normalized IPv4 address

    Returns:
        str: PTR record domain name

    Examples:
        >>> generate_reverse_ptr("192.168.10.5")
        "5.10.168.192.in-addr.arpa"
    """
    octets = ip.split(".")
    # Reverse order
    reversed_octets = octets[::-1]
    ptr = ".".join(reversed_octets) + ".in-addr.arpa"
    return ptr


def get_ip_version(ip_str: str, is_valid: bool, reason: str) -> str:
    """
    Determine IP version

    Args:
        ip_str: Raw IP string
        is_valid: Whether it's a valid IPv4
        reason: Validation status code

    Returns:
        str: "4" (IPv4), "6" (IPv6), or "" (cannot determine)
    """
    if is_valid:
        return "4"
    elif reason == "ipv6_detected":
        return "6"
    else:
        return ""


# Test code
if __name__ == "__main__":
    # Test cases
    test_cases = [
        "192.168.010.005",  # Leading zeros
        "10.0.1.300",       # Out of range
        "10.0.1",           # Less than 4 parts
        "10.0.1.1.2",       # More than 4 parts
        "fe80::1%eth0",     # IPv6
        "127.0.0.1",        # Loopback
        "169.254.10.20",    # APIPA
        "  10.10.10.10  ",  # Whitespace
        "abc.def.ghi.jkl",  # Non-numeric
        "192.168.1.-1",     # Negative
        "192.168.1.255",    # Broadcast
        "192.168.1.0",      # Network address
        "N/A",              # Missing
        "",                 # Empty
    ]

    print("IP Validation Test Results:\n" + "="*80)
    for ip in test_cases:
        valid, canonical, reason = ipv4_validate_and_normalize(ip)
        print(f"\nOriginal IP: '{ip}'")
        print(f"  Valid: {valid}")
        print(f"  Normalized: {canonical}")
        print(f"  Reason: {reason}")

        if valid and canonical:
            print(f"  Type: {classify_ipv4_type(canonical)}")
            print(f"  Subnet: {generate_subnet_cidr(canonical)}")
            print(f"  PTR: {generate_reverse_ptr(canonical)}")
