#!/usr/bin/env python3
"""
MAC Address Validation and Normalization Module

This module validates and normalizes MAC addresses for network inventory systems.

Key features:
1. Support multiple MAC formats (AA-BB-CC, aa:bb:cc, aabb.ccdd.eeff)
2. Validate hexadecimal characters
3. Normalize to standard format (AA:BB:CC:DD:EE:FF)
"""

import re
from typing import Tuple, Optional


def mac_validate_and_normalize(mac_str: str) -> Tuple[bool, Optional[str], str]:
    """
    Validate and normalize MAC address

    This function handles various MAC address formats:
    - Colon-separated: 00:11:22:33:44:55
    - Dash-separated: AA-BB-CC-DD-EE-FF
    - Dot-separated (Cisco): aabb.ccdd.eeff
    - No separator: 001122334455

    Args:
        mac_str: Raw MAC address string

    Returns:
        Tuple[bool, Optional[str], str]:
            - bool: Whether it's a valid MAC
            - Optional[str]: Normalized MAC (if valid)
            - str: Status code/error reason

    Examples:
        >>> mac_validate_and_normalize("AA-BB-CC-DD-EE-FF")
        (True, "AA:BB:CC:DD:EE:FF", "ok")

        >>> mac_validate_and_normalize("aabb.ccdd.eeff")
        (True, "AA:BB:CC:DD:EE:FF", "ok")

        >>> mac_validate_and_normalize("00:11:22:33:44")
        (False, None, "wrong_length")
    """

    # Handle None and empty values
    if mac_str is None or mac_str == "":
        return (False, None, "missing")

    # Convert to string and strip whitespace
    s = str(mac_str).strip()

    # Handle special marker values
    if s.upper() in ["N/A", "NULL", "NONE", ""]:
        return (False, None, "missing")

    # Remove all common separators (-, :, .)
    # This handles all formats: AA-BB-CC, AA:BB:CC, aabb.ccdd.eeff
    cleaned = s.replace("-", "").replace(":", "").replace(".", "")

    # Check for invalid characters (must be hex only)
    if not all(c in "0123456789abcdefABCDEF" for c in cleaned):
        return (False, None, "non_hex_characters")

    # MAC address must be exactly 12 hex characters (6 bytes × 2 hex digits)
    if len(cleaned) != 12:
        return (False, None, "wrong_length")

    # Normalize to uppercase
    cleaned = cleaned.upper()

    # Split into 6 groups of 2 characters
    # "AABBCCDDEEFF" → ["AA", "BB", "CC", "DD", "EE", "FF"]
    groups = [cleaned[i:i+2] for i in range(0, 12, 2)]

    # Join with colon separator (standard format)
    normalized = ":".join(groups)

    return (True, normalized, "ok")


# Test code
if __name__ == "__main__":
    # Test cases
    test_cases = [
        "AA-BB-CC-DD-EE-FF",   # Dash-separated
        "11-22-33-44-55-66",   # Dash-separated (numeric)
        "aabb.ccdd.eeff",      # Cisco format (dot-separated, 4 chars per group)
        "00:11:22:33:44:55",   # Colon-separated
        "00:aa:bb:cc:dd:ee",   # Mixed case
        "001122334455",        # No separators
        "00:11:22:33:44",      # Too short
        "00:11:22:33:44:55:66", # Too long
        "ZZ:11:22:33:44:55",   # Invalid hex
        "N/A",                 # Missing
        "",                    # Empty
    ]

    print("MAC Validation Test Results:\n" + "="*80)
    for mac in test_cases:
        valid, normalized, reason = mac_validate_and_normalize(mac)
        print(f"\nOriginal MAC: '{mac}'")
        print(f"  Valid: {valid}")
        print(f"  Normalized: {normalized}")
        print(f"  Reason: {reason}")
