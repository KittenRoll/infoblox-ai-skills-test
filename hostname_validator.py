#!/usr/bin/env python3
"""
Hostname Validation and Normalization Module

This module validates and normalizes hostnames for network inventory systems.

Key features:
1. Convert to lowercase
2. Preserve existing '-' separators
3. Insert '-' between letter-digit boundaries if not present
"""

import re
from typing import Tuple, Optional


def hostname_validate_and_normalize(hostname_str: str) -> Tuple[bool, Optional[str], str]:
    """
    Validate and normalize hostname

    Normalization rules:
    1. Convert to lowercase
    2. Keep existing '-' separators
    3. Insert '-' between letter and digit if not already present

    Args:
        hostname_str: Raw hostname string

    Returns:
        Tuple[bool, Optional[str], str]:
            - bool: Whether it's a valid hostname
            - Optional[str]: Normalized hostname (if valid)
            - str: Status code/error reason

    Examples:
        >>> hostname_validate_and_normalize("HOST01")
        (True, "host-01", "ok")

        >>> hostname_validate_and_normalize("host-02")
        (True, "host-02", "ok")

        >>> hostname_validate_and_normalize("iot-cam01")
        (True, "iot-cam-01", "ok")

        >>> hostname_validate_and_normalize("dns-google")
        (True, "dns-google", "ok")
    """

    # Handle None and empty values
    if hostname_str is None or hostname_str == "":
        return (False, None, "missing")

    # Convert to string and strip whitespace
    s = str(hostname_str).strip()

    # Handle special marker values
    if s.upper() in ["N/A", "NULL", "NONE", ""]:
        return (False, None, "missing")

    # Step 1: Convert to lowercase
    normalized = s.lower()

    # Step 2: Insert '-' between letter-digit boundaries if not present
    # We need to check for patterns like "abc123" and convert to "abc-123"
    # But keep "abc-123" as is (already has separator)

    result = []
    prev_char = ""

    for i, char in enumerate(normalized):
        # Check if we need to insert a '-'
        # Insert '-' if:
        # - Previous char is a letter AND current char is a digit
        # - Previous char is a digit AND current char is a letter
        # - AND the previous char is not already a '-'

        if i > 0:
            prev_is_letter = prev_char.isalpha()
            prev_is_digit = prev_char.isdigit()
            curr_is_letter = char.isalpha()
            curr_is_digit = char.isdigit()

            # Check if we're crossing from letter to digit or digit to letter
            if (prev_is_letter and curr_is_digit) or (prev_is_digit and curr_is_letter):
                # Only insert if the last added character wasn't a separator
                if result and result[-1] != '-':
                    result.append('-')

        result.append(char)
        prev_char = char

    normalized = ''.join(result)

    # Validate hostname format (basic check)
    # Hostnames should only contain: letters, digits, hyphens
    # Cannot start or end with hyphen
    if not re.match(r'^[a-z0-9]([a-z0-9\-]*[a-z0-9])?$', normalized):
        return (False, None, "invalid_format")

    return (True, normalized, "ok")


def validate_fqdn(fqdn_str: str, hostname: str) -> Tuple[bool, str]:
    """
    Validate FQDN and check consistency with hostname

    Args:
        fqdn_str: Raw FQDN string
        hostname: Normalized hostname

    Returns:
        Tuple[bool, str]:
            - bool: Whether FQDN is consistent with hostname
            - str: Status code

    Examples:
        >>> validate_fqdn("host-02.local", "host-02")
        (True, "consistent")

        >>> validate_fqdn("wrong.local", "host-02")
        (False, "inconsistent")
    """

    if not fqdn_str or fqdn_str.strip() == "":
        return (True, "no_fqdn")  # Not an error if FQDN is missing

    fqdn_lower = fqdn_str.strip().lower()

    # Check if FQDN starts with the hostname
    if fqdn_lower.startswith(hostname + "."):
        return (True, "consistent")
    else:
        return (False, "inconsistent")


# Test code
if __name__ == "__main__":
    # Test cases
    test_cases = [
        "HOST01",        # Uppercase, no separator
        "host-02",       # Already normalized
        "host03",        # No separator between letter and digit
        "iot-cam01",     # Has separator, but not at letter-digit boundary
        "dns-google",    # All letters
        "srv-10",        # Already has separator
        "local-test",    # All letters with separator
        "badhost",       # All letters, no separator needed
        "host-apipa",    # All letters with separator
        "printer-01",    # Already normalized
        "missing-ip",    # All letters with separator
        "SRV10ABC",      # Mixed: letters-digits-letters
        "",              # Empty
        "N/A",           # Special marker
    ]

    print("Hostname Validation Test Results:\n" + "="*80)
    for hostname in test_cases:
        valid, normalized, reason = hostname_validate_and_normalize(hostname)
        print(f"\nOriginal: '{hostname}'")
        print(f"  Valid: {valid}")
        print(f"  Normalized: {normalized}")
        print(f"  Reason: {reason}")

    # Test FQDN validation
    print("\n\n" + "="*80)
    print("FQDN Validation Test Results:\n" + "="*80)
    fqdn_tests = [
        ("host-02.local", "host-02"),
        ("host-02.corp.example.com", "host-02"),
        ("wrong.local", "host-02"),
        ("", "host-02"),
    ]

    for fqdn, hostname in fqdn_tests:
        consistent, reason = validate_fqdn(fqdn, hostname)
        print(f"\nFQDN: '{fqdn}', Hostname: '{hostname}'")
        print(f"  Consistent: {consistent}")
        print(f"  Reason: {reason}")
