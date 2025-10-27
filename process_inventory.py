#!/usr/bin/env python3
"""
Network Inventory Data Cleaning - Main Processing Script

This script is the core of the data cleaning pipeline, responsible for:
1. Reading raw CSV data (inventory_raw.csv)
2. Applying validation and normalization rules
3. Generating cleaned CSV (inventory_clean.csv)
4. Generating anomaly report (anomalies.json)

Usage:
    python process_inventory.py [--use-llm]

    --use-llm: Enable LLM-based classification for device_type and site (requires ANTHROPIC_API_KEY)
"""

import csv
import json
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from ip_validator import (
    ipv4_validate_and_normalize,
    classify_ipv4_type,
    generate_subnet_cidr,
    generate_reverse_ptr,
    get_ip_version
)
from mac_validator import mac_validate_and_normalize
from hostname_validator import (
    hostname_validate_and_normalize,
    validate_fqdn
)
from owner_validator import parse_owner_field
from device_type_confidence import calculate_device_type_confidence


class InventoryProcessor:
    """Inventory data processor"""

    def __init__(self, input_csv: str, llm_classifier: Optional[Any] = None):
        """
        Initialize processor

        Args:
            input_csv: Input CSV file path
            llm_classifier: Optional LLMClassifier instance for device_type and site normalization
        """
        self.input_csv = Path(input_csv)
        self.llm_classifier = llm_classifier
        self.anomalies: List[Dict[str, Any]] = []  # Store all anomaly records
        self.normalization_stats = {
            "total_records": 0,
            "valid_ipv4": 0,
            "invalid_ipv4": 0,
            "ipv6_detected": 0,
            "valid_mac": 0,
            "invalid_mac": 0,
            "valid_hostname": 0,
            "invalid_hostname": 0,
        }

    def process_ip_field(self, raw_ip: str, source_row_id: str) -> Dict[str, Any]:
        """
        Process IP address field

        This is the first step of data cleaning: validate and normalize IP addresses

        Args:
            raw_ip: Raw IP address
            source_row_id: Source record ID (for tracking)

        Returns:
            Dict containing: ip, ip_valid, ip_version, subnet_cidr, reverse_ptr,
                           normalization_steps
        """
        # Validate and normalize
        valid, canonical, reason = ipv4_validate_and_normalize(raw_ip)

        # Initialize normalization steps record
        steps = ["ip_trim"]  # First step is always to trim whitespace

        if valid and canonical:
            # Successfully normalized IPv4 address
            steps.extend(["ip_parse", "ip_normalize"])

            # Check if leading zeros were removed
            if raw_ip != canonical and raw_ip.strip() != canonical:
                steps.append("leading_zeros_removed")

            # Generate derived fields
            subnet = generate_subnet_cidr(canonical)
            reverse_ptr = generate_reverse_ptr(canonical)
            ip_type = classify_ipv4_type(canonical)

            # Check for potential issues
            if ip_type == "loopback":
                self._add_anomaly(
                    source_row_id,
                    field="ip",
                    issue_type="loopback_address",
                    value=canonical,
                    recommended_action="Review if loopback address is intended for production inventory"
                )

            if ip_type == "broadcast_or_network":
                self._add_anomaly(
                    source_row_id,
                    field="ip",
                    issue_type="possible_network_or_broadcast",
                    value=canonical,
                    recommended_action="Verify if this is a network/broadcast address or a valid host IP"
                )

            if ip_type == "link_local_apipa":
                self._add_anomaly(
                    source_row_id,
                    field="ip",
                    issue_type="apipa_address",
                    value=canonical,
                    recommended_action="APIPA address suggests DHCP failure - check network configuration"
                )

            result = {
                "ip": canonical,
                "ip_valid": "true",
                "ip_version": "4",
                "subnet_cidr": subnet,
                "reverse_ptr": reverse_ptr,
                "normalization_steps": "|".join(steps)
            }

            self.normalization_stats["valid_ipv4"] += 1

        else:
            # Invalid IP address
            steps.append(f"ip_invalid_{reason}")

            # Determine IP version (even if invalid)
            ip_version = get_ip_version(raw_ip, False, reason)

            # Record anomaly
            self._add_anomaly(
                source_row_id,
                field="ip",
                issue_type=reason,
                value=str(raw_ip).strip() if raw_ip else "",
                recommended_action=self._get_recommended_action(reason)
            )

            result = {
                "ip": str(raw_ip).strip() if raw_ip else "",  # Keep original value
                "ip_valid": "false",
                "ip_version": ip_version,
                "subnet_cidr": "",
                "reverse_ptr": "",
                "normalization_steps": "|".join(steps)
            }

            if reason == "ipv6_detected":
                self.normalization_stats["ipv6_detected"] += 1
            else:
                self.normalization_stats["invalid_ipv4"] += 1

        return result

    def process_mac_field(self, raw_mac: str, source_row_id: str) -> Dict[str, Any]:
        """
        Process MAC address field

        Args:
            raw_mac: Raw MAC address
            source_row_id: Source record ID (for tracking)

        Returns:
            Dict containing: mac, mac_valid
        """
        # Validate and normalize
        valid, normalized, reason = mac_validate_and_normalize(raw_mac)

        if valid and normalized:
            # Successfully normalized MAC address
            self.normalization_stats["valid_mac"] += 1
            return {
                "mac": normalized,
                "mac_valid": "true"
            }
        else:
            # Invalid MAC address
            self.normalization_stats["invalid_mac"] += 1

            # Record anomaly only if not just missing
            if reason != "missing":
                self._add_anomaly(
                    source_row_id,
                    field="mac",
                    issue_type=reason,
                    value=str(raw_mac).strip() if raw_mac else "",
                    recommended_action=self._get_mac_recommended_action(reason)
                )

            return {
                "mac": str(raw_mac).strip() if raw_mac else "",
                "mac_valid": "false"
            }

    def process_hostname_field(self, raw_hostname: str, raw_fqdn: str, source_row_id: str) -> Dict[str, Any]:
        """
        Process hostname and FQDN fields

        Args:
            raw_hostname: Raw hostname
            raw_fqdn: Raw FQDN
            source_row_id: Source record ID (for tracking)

        Returns:
            Dict containing: hostname, hostname_valid, fqdn, fqdn_consistent
        """
        # Validate and normalize hostname
        valid, normalized, reason = hostname_validate_and_normalize(raw_hostname)

        if valid and normalized:
            # Successfully normalized hostname
            self.normalization_stats["valid_hostname"] += 1

            # Check FQDN consistency
            fqdn_consistent, fqdn_reason = validate_fqdn(raw_fqdn, normalized)

            if not fqdn_consistent:
                self._add_anomaly(
                    source_row_id,
                    field="fqdn",
                    issue_type="inconsistent_with_hostname",
                    value=f"hostname={normalized}, fqdn={raw_fqdn}",
                    recommended_action="Ensure FQDN starts with hostname"
                )

            return {
                "hostname": normalized,
                "hostname_valid": "true",
                "fqdn": raw_fqdn.strip().lower() if raw_fqdn else "",
                "fqdn_consistent": "true" if fqdn_consistent else "false"
            }
        else:
            # Invalid hostname
            self.normalization_stats["invalid_hostname"] += 1

            # Record anomaly only if not just missing
            if reason != "missing":
                self._add_anomaly(
                    source_row_id,
                    field="hostname",
                    issue_type=reason,
                    value=str(raw_hostname).strip() if raw_hostname else "",
                    recommended_action="Correct hostname format (alphanumeric and hyphens only)"
                )

            return {
                "hostname": str(raw_hostname).strip() if raw_hostname else "",
                "hostname_valid": "false",
                "fqdn": raw_fqdn.strip() if raw_fqdn else "",
                "fqdn_consistent": ""
            }

    def _get_mac_recommended_action(self, reason: str) -> str:
        """
        Return recommended remediation action for MAC address errors

        Args:
            reason: Error reason code

        Returns:
            str: Description of recommended action
        """
        action_map = {
            "non_hex_characters": "Remove non-hexadecimal characters from MAC address",
            "wrong_length": "Ensure MAC address has exactly 12 hexadecimal characters (6 bytes)",
        }
        return action_map.get(reason, "Review and correct MAC address format")

    def process_owner_field(self, raw_owner: str) -> Dict[str, str]:
        """
        Process owner field using deterministic regex parsing

        This uses regex rather than LLM because the owner data in this
        dataset is structured and predictable. See llm_classifier.py for
        examples of when LLM would be more appropriate.

        Args:
            raw_owner: Raw owner string

        Returns:
            Dict containing: owner (original), owner_email, owner_team
        """
        # Parse using regex
        owner_email, owner_team = parse_owner_field(raw_owner)

        return {
            "owner": raw_owner.strip() if raw_owner else "",
            "owner_email": owner_email,
            "owner_team": owner_team
        }

    def process_device_type_field(
        self,
        raw_device_type: str,
        hostname: str = "",
        notes: str = ""
    ) -> Dict[str, str]:
        """
        Process device type field using LLM classification or deterministic confidence

        This is where LLM is ACTUALLY NEEDED because:
        - Device type field may be empty or ambiguous
        - Need to infer from notes (e.g., "db host" → "database_server")
        - Notes have semantic meaning (e.g., "edge gw?" → "gateway")

        If LLM is not available, we calculate confidence based on keyword matching
        between device_type and hostname/notes.

        Args:
            raw_device_type: Raw device type field
            hostname: Hostname (may contain hints)
            notes: Notes field (may contain device description)

        Returns:
            Dict containing: device_type, device_type_confidence
        """
        if self.llm_classifier:
            # Use LLM to classify
            try:
                device_type, confidence = self.llm_classifier.classify_device_type(
                    raw_device_type, hostname, notes
                )
                return {
                    "device_type": device_type,
                    "device_type_confidence": confidence
                }
            except Exception as e:
                # Fallback to raw value if LLM fails
                device_type_normalized = raw_device_type.lower() if raw_device_type else ""
                confidence = calculate_device_type_confidence(
                    device_type_normalized, hostname, notes
                )
                return {
                    "device_type": device_type_normalized,
                    "device_type_confidence": confidence
                }
        else:
            # No LLM available, use deterministic confidence calculation
            device_type_normalized = raw_device_type.lower() if raw_device_type else ""
            confidence = calculate_device_type_confidence(
                device_type_normalized, hostname, notes
            )
            return {
                "device_type": device_type_normalized,
                "device_type_confidence": confidence
            }

    def process_site_field(self, raw_site: str) -> Dict[str, str]:
        """
        Process site field using LLM normalization

        This is where LLM is USEFUL because:
        - Inconsistent casing ("BLR Campus" vs "BLR campus")
        - Abbreviations ("HQ" vs "Headquarters")
        - Different formats ("HQ Bldg 1" vs "HQ BUILDING-1")

        Args:
            raw_site: Raw site name

        Returns:
            Dict containing: site (original), site_normalized
        """
        if self.llm_classifier:
            # Use LLM to normalize
            try:
                site_normalized = self.llm_classifier.normalize_site(raw_site)
                return {
                    "site": raw_site.strip() if raw_site else "",
                    "site_normalized": site_normalized
                }
            except Exception as e:
                # Fallback to simple normalization if LLM fails
                return {
                    "site": raw_site.strip() if raw_site else "",
                    "site_normalized": raw_site.lower().replace(" ", "_").replace("-", "_") if raw_site else ""
                }
        else:
            # No LLM available, use simple normalization
            return {
                "site": raw_site.strip() if raw_site else "",
                "site_normalized": raw_site.lower().replace(" ", "_").replace("-", "_") if raw_site else ""
            }

    def _get_recommended_action(self, reason: str) -> str:
        """
        Return recommended remediation action based on error reason

        Args:
            reason: Error reason code

        Returns:
            str: Description of recommended action
        """
        action_map = {
            "missing": "Populate IP address or mark record as inactive",
            "ipv6_detected": "Process with IPv6 validation pipeline if needed, or convert to IPv4",
            "wrong_part_count": "Correct IP format to dotted-decimal notation (xxx.xxx.xxx.xxx)",
            "empty_octet": "Fill in missing octets in IP address",
            "non_numeric": "Remove non-numeric characters from IP address",
            "negative_octet": "Replace negative values with valid 0-255 range",
            "octet_out_of_range": "Correct octets to be within 0-255 range",
            "non_decimal_format": "Convert to decimal format"
        }
        return action_map.get(reason, "Review and correct IP address format")

    def _add_anomaly(
        self,
        source_row_id: str,
        field: str,
        issue_type: str,
        value: str,
        recommended_action: str
    ):
        """
        Add anomaly record

        Anomaly reporting is a critical part of IPAM systems, used for:
        - Manual review
        - Generating remediation tasks
        - Data quality monitoring

        Args:
            source_row_id: Source record ID
            field: Field name with issue
            issue_type: Type of issue
            value: Problematic value
            recommended_action: Recommended remediation action
        """
        # Check if anomaly record already exists for this row_id
        existing = next(
            (a for a in self.anomalies if a["source_row_id"] == source_row_id),
            None
        )

        issue = {
            "field": field,
            "type": issue_type,
            "value": value
        }

        if existing:
            # Add to existing record's issues list
            existing["issues"].append(issue)
            # Update recommended actions (if multiple issues)
            if recommended_action not in existing["recommended_actions"]:
                existing["recommended_actions"].append(recommended_action)
        else:
            # Create new anomaly record
            self.anomalies.append({
                "source_row_id": source_row_id,
                "issues": [issue],
                "recommended_actions": [recommended_action]
            })

    def process_csv(self, output_csv: str, anomalies_json: str):
        """
        Process complete CSV file

        Args:
            output_csv: Output CSV file path
            anomalies_json: Anomalies JSON file path
        """
        print(f"Processing: {self.input_csv}")
        print("="*80)

        with open(self.input_csv, 'r', newline='', encoding='utf-8') as infile, \
             open(output_csv, 'w', newline='', encoding='utf-8') as outfile:

            reader = csv.DictReader(infile)

            # Define output CSV field order (according to task requirements schema)
            output_fieldnames = [
                # IP-related fields
                "ip",
                "ip_valid",
                "ip_version",
                "subnet_cidr",
                "reverse_ptr",
                # Hostname-related fields (placeholder, to be implemented in next steps)
                "hostname",
                "hostname_valid",
                "fqdn",
                "fqdn_consistent",
                # MAC address (placeholder)
                "mac",
                "mac_valid",
                # Owner information (placeholder)
                "owner",
                "owner_email",
                "owner_team",
                # Device type (placeholder)
                "device_type",
                "device_type_confidence",
                # Site (placeholder)
                "site",
                "site_normalized",
                # Metadata
                "source_row_id",
                "normalization_steps",
                # Other fields from raw data
                "notes"
            ]

            writer = csv.DictWriter(outfile, fieldnames=output_fieldnames)
            writer.writeheader()

            # Process row by row
            for row in reader:
                self.normalization_stats["total_records"] += 1

                source_row_id = row.get("source_row_id", "")
                raw_ip = row.get("ip", "")
                raw_mac = row.get("mac", "")
                raw_hostname = row.get("hostname", "")
                raw_fqdn = row.get("fqdn", "")
                raw_owner = row.get("owner", "")
                raw_device_type = row.get("device_type", "")
                raw_site = row.get("site", "")
                raw_notes = row.get("notes", "")

                # Process IP field
                ip_result = self.process_ip_field(raw_ip, source_row_id)

                # Process MAC field
                mac_result = self.process_mac_field(raw_mac, source_row_id)

                # Process hostname and FQDN fields
                hostname_result = self.process_hostname_field(raw_hostname, raw_fqdn, source_row_id)

                # Process owner field
                owner_result = self.process_owner_field(raw_owner)

                # Process device type field (with LLM if available)
                device_type_result = self.process_device_type_field(
                    raw_device_type,
                    hostname=hostname_result["hostname"],
                    notes=raw_notes
                )

                # Process site field (with LLM if available)
                site_result = self.process_site_field(raw_site)

                # Build output row
                output_row = {
                    # IP fields (processed)
                    "ip": ip_result["ip"],
                    "ip_valid": ip_result["ip_valid"],
                    "ip_version": ip_result["ip_version"],
                    "subnet_cidr": ip_result["subnet_cidr"],
                    "reverse_ptr": ip_result["reverse_ptr"],

                    # Hostname fields (processed)
                    "hostname": hostname_result["hostname"],
                    "hostname_valid": hostname_result["hostname_valid"],
                    "fqdn": hostname_result["fqdn"],
                    "fqdn_consistent": hostname_result["fqdn_consistent"],

                    # MAC address (processed)
                    "mac": mac_result["mac"],
                    "mac_valid": mac_result["mac_valid"],

                    # Owner (processed)
                    "owner": owner_result["owner"],
                    "owner_email": owner_result["owner_email"],
                    "owner_team": owner_result["owner_team"],

                    # Device type (processed with LLM if available)
                    "device_type": device_type_result["device_type"],
                    "device_type_confidence": device_type_result["device_type_confidence"],

                    # Site (processed with LLM if available)
                    "site": site_result["site"],
                    "site_normalized": site_result["site_normalized"],

                    # Metadata
                    "source_row_id": source_row_id,
                    "normalization_steps": ip_result["normalization_steps"],

                    # Other
                    "notes": row.get("notes", "")
                }

                writer.writerow(output_row)

                # Print progress
                if self.normalization_stats["total_records"] % 5 == 0:
                    print(f"Processed {self.normalization_stats['total_records']} records...")

        # Write anomaly report
        with open(anomalies_json, 'w', encoding='utf-8') as f:
            json.dump(self.anomalies, f, indent=2, ensure_ascii=False)

        # Print statistics
        self._print_statistics()

        print(f"\nGenerated: {output_csv}")
        print(f"Generated: {anomalies_json}")

    def _print_statistics(self):
        """Print processing statistics"""
        print("\n" + "="*80)
        print("Processing Statistics:")
        print("-"*80)
        print(f"Total records:     {self.normalization_stats['total_records']}")
        print(f"Valid IPv4:        {self.normalization_stats['valid_ipv4']}")
        print(f"Invalid IPv4:      {self.normalization_stats['invalid_ipv4']}")
        print(f"IPv6 detected:     {self.normalization_stats['ipv6_detected']}")
        print(f"Valid MAC:         {self.normalization_stats['valid_mac']}")
        print(f"Invalid MAC:       {self.normalization_stats['invalid_mac']}")
        print(f"Valid Hostname:    {self.normalization_stats['valid_hostname']}")
        print(f"Invalid Hostname:  {self.normalization_stats['invalid_hostname']}")
        print(f"Anomalies found:   {len(self.anomalies)}")
        print("="*80)


def main():
    """Main function"""
    # File path configuration
    HERE = Path(__file__).parent
    INPUT_CSV = HERE / "ai-skills-test-packet[41][54]" / "inventory_raw.csv"
    OUTPUT_CSV = HERE / "inventory_clean.csv"
    ANOMALIES_JSON = HERE / "anomalies.json"
    PROMPTS_MD = HERE / "prompts.md"

    # Check for --use-llm flag
    use_llm = "--use-llm" in sys.argv

    # Initialize LLM classifier if requested
    llm_classifier = None
    if use_llm:
        try:
            # Import and initialize LLM classifier
            from llm_classifier import LLMClassifier

            # Get API key from environment
            api_key = os.environ.get("ANTHROPIC_API_KEY")

            if not api_key:
                print("WARNING: --use-llm flag provided but ANTHROPIC_API_KEY not set")
                print("Continuing with simple normalization (no LLM)...")
                print("To use LLM, set your API key:")
                print("  export ANTHROPIC_API_KEY='your-key-here'")
                print("="*80)
            else:
                llm_classifier = LLMClassifier(api_key=api_key, log_prompts=True)
                print("LLM classifier initialized (Claude API)")
                print("  - device_type: LLM-based classification")
                print("  - site: LLM-based normalization")
                print("  - Prompts will be logged to prompts.md")
                print("="*80)
        except ImportError:
            print("ERROR: llm_classifier.py not found")
            print("Continuing without LLM classification...")
            print("="*80)
        except Exception as e:
            print(f"ERROR: Failed to initialize LLM classifier: {e}")
            print("Continuing without LLM classification...")
            print("="*80)
    else:
        print("Running in deterministic-only mode (no LLM)")
        print("  - device_type: Simple lowercase normalization")
        print("  - site: Simple underscore normalization")
        print("")
        print("To enable LLM classification:")
        print("  1. Set ANTHROPIC_API_KEY environment variable")
        print("  2. Run with: python process_inventory.py --use-llm")
        print("="*80)

    # Create processor and run
    processor = InventoryProcessor(INPUT_CSV, llm_classifier=llm_classifier)
    processor.process_csv(OUTPUT_CSV, ANOMALIES_JSON)

    # Export prompts if LLM was used
    if llm_classifier:
        llm_classifier.export_prompts_to_markdown(str(PROMPTS_MD))
        print(f"\nLLM prompts logged to: {PROMPTS_MD}")


if __name__ == "__main__":
    main()
