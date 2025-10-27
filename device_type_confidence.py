#!/usr/bin/env python3
"""
Device Type Confidence Calculator - Deterministic Approach

This module calculates confidence scores for device_type field based on
correlation with hostname and notes fields.

This uses deterministic rules (keyword matching) rather than LLM because:
1. Simple pattern matching is fast and reliable
2. Provides transparency in confidence scoring
3. No API costs
4. Works offline

For more advanced semantic understanding, see llm_classifier.py
"""

from typing import Dict


def calculate_device_type_confidence(
    device_type: str,
    hostname: str,
    notes: str
) -> str:
    """
    Calculate confidence score for device_type based on hostname and notes

    Logic:
    1. If no device_type provided → return "" (empty)
    2. Check if hostname or notes contain keywords that support the device_type
    3. Return "high" if keywords match, "medium" if no supporting evidence

    Args:
        device_type: Device type value (e.g., "server", "switch", "printer")
        hostname: Normalized hostname
        notes: Original notes field

    Returns:
        str: "high", "medium", or "" (empty if no device_type)

    Examples:
        >>> calculate_device_type_confidence("server", "host-01", "db host")
        "high"  # hostname has "host", notes has relevant keywords

        >>> calculate_device_type_confidence("printer", "printer-01", "")
        "high"  # hostname matches perfectly

        >>> calculate_device_type_confidence("router", "mystery-box", "")
        "medium"  # has device_type but no supporting evidence

        >>> calculate_device_type_confidence("", "host-01", "some notes")
        ""  # no device_type provided
    """
    # If no device_type, return empty
    if not device_type or device_type.strip() == "":
        return ""

    # Normalize for comparison
    device_lower = device_type.lower().strip()
    hostname_lower = hostname.lower().strip() if hostname else ""
    notes_lower = notes.lower().strip() if notes else ""

    # Keyword patterns for each device type
    # Format: device_type -> list of keywords to look for in hostname/notes
    keyword_patterns = {
        "server": ["srv", "server", "host", "db", "database", "web", "app", "application"],
        "database_server": ["db", "database", "sql", "mysql", "postgres", "mongo"],
        "web_server": ["web", "www", "http", "nginx", "apache"],
        "application_server": ["app", "application"],
        "switch": ["sw", "switch"],
        "router": ["gw", "gateway", "router", "rt", "edge"],
        "gateway": ["gw", "gateway", "edge"],
        "firewall": ["fw", "firewall", "security"],
        "printer": ["print", "printer"],
        "iot": ["iot"],
        "iot_device": ["iot", "sensor", "device"],
        "camera": ["cam", "camera", "cctv"],
        "access_point": ["ap", "access", "wifi", "wireless"],
        "storage": ["nas", "san", "storage"],
        "other": []  # No specific keywords for "other"
    }

    # Get keywords for this device type
    keywords = keyword_patterns.get(device_lower, [])

    # Check if any keyword appears in hostname or notes
    for keyword in keywords:
        if keyword in hostname_lower or keyword in notes_lower:
            return "high"

    # Has device_type but no supporting evidence
    return "medium"


# Test code
if __name__ == "__main__":
    print("Device Type Confidence Calculator - Test Cases")
    print("=" * 80)

    test_cases = [
        # (device_type, hostname, notes, expected_confidence)
        ("server", "host-01", "db host", "high"),
        ("server", "srv-10", "", "high"),
        ("printer", "printer-01", "", "high"),
        ("switch", "sw-core-01", "", "high"),
        ("router", "gw-edge", "edge gw?", "high"),
        ("iot", "iot-cam-01", "camera PoE", "high"),
        ("camera", "iot-cam-01", "camera PoE on port 3", "high"),
        ("server", "mystery-box", "", "medium"),
        ("router", "dns-google", "", "medium"),
        ("", "host-01", "some notes", ""),
        ("database_server", "db-host-01", "db host", "high"),
        ("gateway", "edge-gw", "edge gw?", "high"),
    ]

    print("\nTest Results:")
    print("-" * 80)

    passed = 0
    failed = 0

    for device_type, hostname, notes, expected in test_cases:
        result = calculate_device_type_confidence(device_type, hostname, notes)
        status = "PASS" if result == expected else "FAIL"

        if status == "PASS":
            passed += 1
        else:
            failed += 1

        print(f"\n{status}: device_type='{device_type}', hostname='{hostname}', notes='{notes}'")
        print(f"  Expected: '{expected}', Got: '{result}'")

    print("\n" + "=" * 80)
    print(f"Test Summary: {passed} passed, {failed} failed")
    print("=" * 80)
