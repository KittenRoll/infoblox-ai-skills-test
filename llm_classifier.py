#!/usr/bin/env python3
"""
LLM-based Data Classification Module

This module provides LLM-based classification for ambiguous fields where
deterministic rules are insufficient:

1. device_type: Infer from notes, hostname, etc.
2. site_normalized: Normalize site names to consistent format
3. owner parsing (example): For unstructured owner data

NOTE: This is a REFERENCE IMPLEMENTATION showing how to use LLMs.
      For the current dataset, owner parsing uses regex (owner_validator.py)
      because the data is structured and deterministic rules work perfectly.

Usage:
    # Requires Anthropic API key
    export ANTHROPIC_API_KEY="your-key-here"

    # Or in code:
    classifier = LLMClassifier(api_key="your-key-here")
    result = classifier.classify_device_type(...)
"""

import json
import time
from typing import Dict, List, Optional, Tuple
from datetime import datetime


class LLMClassifier:
    """
    LLM-based classifier using Claude API

    This class handles:
    - Device type classification
    - Site name normalization
    - Owner field parsing (for unstructured cases)
    - Prompt logging for documentation
    """

    def __init__(self, api_key: Optional[str] = None, log_prompts: bool = True):
        """
        Initialize LLM classifier

        Args:
            api_key: Anthropic API key (optional, can use env var)
            log_prompts: Whether to log prompts to prompts.md
        """
        self.api_key = api_key
        self.log_prompts = log_prompts
        self.prompt_log: List[Dict] = []

        # Import anthropic library only if API key provided
        if api_key:
            try:
                import anthropic
                self.client = anthropic.Anthropic(api_key=api_key)
            except ImportError:
                raise ImportError(
                    "anthropic package not installed. "
                    "Install with: pip install anthropic"
                )
        else:
            self.client = None

    def _call_llm(
        self,
        prompt: str,
        max_tokens: int = 200,
        temperature: float = 0.0
    ) -> str:
        """
        Call Claude API with error handling

        Args:
            prompt: User prompt
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature (0.0 = deterministic)

        Returns:
            str: LLM response text

        Raises:
            RuntimeError: If API key not set or API call fails
        """
        if not self.client:
            raise RuntimeError(
                "No API key provided. Initialize with: "
                "LLMClassifier(api_key='your-key')"
            )

        try:
            # Call Claude API
            # Task requirement: temperature ≤ 0.2
            # We use 0.0 for maximum determinism
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=max_tokens,
                temperature=temperature,
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )

            response_text = response.content[0].text

            # Log prompt and response if enabled
            if self.log_prompts:
                self.prompt_log.append({
                    "timestamp": datetime.now().isoformat(),
                    "prompt": prompt,
                    "response": response_text,
                    "model": "claude-3-5-sonnet-20241022",
                    "temperature": temperature,
                    "max_tokens": max_tokens
                })

            return response_text

        except Exception as e:
            raise RuntimeError(f"LLM API call failed: {str(e)}")

    # ========================================================================
    # DEVICE TYPE CLASSIFICATION
    # ========================================================================

    def classify_device_type(
        self,
        device_type: str,
        hostname: str = "",
        notes: str = ""
    ) -> Tuple[str, str]:
        """
        Classify device type using LLM

        This is where LLM is ACTUALLY NEEDED because:
        - Device type field may be empty
        - Need to infer from notes (e.g., "db host" → "database")
        - Notes have semantic meaning (e.g., "edge gw?" → "gateway")

        Args:
            device_type: Raw device type field
            hostname: Hostname (may contain hints)
            notes: Notes field (may contain device description)

        Returns:
            Tuple[str, str]: (normalized_device_type, confidence)

        Examples:
            >>> classify_device_type("", "db-host-01", "db host")
            ("database_server", "high")

            >>> classify_device_type("", "edge-gw", "edge gw?")
            ("gateway", "medium")
        """

        prompt = f"""You are a network device classifier for IPAM systems.

Given the following information about a network device, classify its type.

Input:
- device_type field: "{device_type}"
- hostname: "{hostname}"
- notes: "{notes}"

Task: Determine the most appropriate device type from this list:
- server
- database_server
- web_server
- application_server
- switch
- router
- gateway
- firewall
- printer
- iot_device
- camera
- access_point
- storage
- other

Output ONLY valid JSON:
{{
  "device_type": "<one of the types above>",
  "confidence": "<high|medium|low>"
}}

Rules:
1. Use "server" as default if uncertain
2. Set confidence based on clarity of evidence:
   - high: Explicit type or clear indicators
   - medium: Reasonable inference from hostname/notes
   - low: Guessing with minimal evidence
3. Consider all fields (device_type, hostname, notes)
4. Common patterns:
   - "db", "database" → database_server
   - "gw", "gateway" → gateway
   - "sw", "switch" → switch
   - "fw", "firewall" → firewall
   - "cam", "camera" → camera
   - "iot" → iot_device

Examples:
Input: device_type="", hostname="db-host-01", notes="db host"
Output: {{"device_type": "database_server", "confidence": "high"}}

Input: device_type="server", hostname="srv-10", notes=""
Output: {{"device_type": "server", "confidence": "high"}}

Input: device_type="", hostname="edge-gw", notes="edge gw?"
Output: {{"device_type": "gateway", "confidence": "medium"}}
"""

        try:
            response = self._call_llm(prompt, max_tokens=100, temperature=0.0)
            result = json.loads(response)

            return (
                result.get("device_type", "other"),
                result.get("confidence", "low")
            )
        except Exception as e:
            # Fallback to device_type field or "other"
            return (device_type.lower() if device_type else "other", "low")

    # ========================================================================
    # SITE NAME NORMALIZATION
    # ========================================================================

    def normalize_site(self, site: str) -> str:
        """
        Normalize site names using LLM

        This is where LLM is USEFUL because:
        - Inconsistent casing ("BLR Campus" vs "BLR campus")
        - Abbreviations ("HQ" vs "Headquarters")
        - Different formats ("HQ Bldg 1" vs "HQ BUILDING-1")

        Args:
            site: Raw site name

        Returns:
            str: Normalized site name

        Examples:
            >>> normalize_site("BLR Campus")
            "blr_campus"

            >>> normalize_site("HQ Bldg 1")
            "hq_building_1"

            >>> normalize_site("Lab-1")
            "lab_1"
        """

        if not site or site.strip() == "":
            return ""

        prompt = f"""You are normalizing site/location names for a network inventory system.

Input site name: "{site}"

Task: Normalize to a consistent format following these rules:
1. Convert to lowercase
2. Replace spaces with underscores
3. Expand common abbreviations:
   - "Bldg" → "building"
   - "HQ" → "hq" (keep as is, it's clear)
   - "Lab" → "lab" (keep as is)
4. Remove special characters except underscores
5. Be consistent across similar names

Output ONLY the normalized site name (no JSON, just the name).

Examples:
Input: "BLR Campus"
Output: blr_campus

Input: "HQ Bldg 1"
Output: hq_building_1

Input: "Lab-1"
Output: lab_1

Input: "HQ BUILDING-1"
Output: hq_building_1

Input: "N/A"
Output:

Now normalize: "{site}"
"""

        try:
            normalized = self._call_llm(prompt, max_tokens=50, temperature=0.0)
            return normalized.strip().lower()
        except Exception as e:
            # Fallback: simple normalization
            return site.lower().replace(" ", "_").replace("-", "_")

    # ========================================================================
    # OWNER PARSING (Example - Not used in current pipeline)
    # ========================================================================

    def parse_owner_with_llm(self, owner: str) -> Tuple[str, str]:
        """
        Parse owner field using LLM (EXAMPLE ONLY)

        NOTE: This is NOT used in the current pipeline because
              the owner data is structured enough for regex.

              This is here as an example of when LLM would be useful.

        Use cases where LLM would be better than regex:
        - "Contact John from DevOps - john@company.com"
        - "Maintained by Platform team (alice@corp.com)"
        - "維護團隊 support@company.tw" (multilingual)

        Args:
            owner: Raw owner string

        Returns:
            Tuple[str, str]: (owner_email, owner_team)
        """

        if not owner or owner.strip() == "":
            return ("", "")

        prompt = f"""Parse the owner field and extract email and team.

Input: "{owner}"

Output ONLY valid JSON:
{{
  "owner_email": "email@example.com or empty string",
  "owner_team": "team name or empty string"
}}

Examples:
Input: "priya (platform) priya@corp.example.com"
Output: {{"owner_email": "priya@corp.example.com", "owner_team": "platform"}}

Input: "ops"
Output: {{"owner_email": "", "owner_team": "ops"}}

Input: "Contact DevOps team at devops@company.com"
Output: {{"owner_email": "devops@company.com", "owner_team": "devops"}}
"""

        try:
            response = self._call_llm(prompt, max_tokens=100, temperature=0.0)
            result = json.loads(response)

            return (
                result.get("owner_email", ""),
                result.get("owner_team", "")
            )
        except Exception as e:
            return ("", "")

    # ========================================================================
    # PROMPT LOGGING
    # ========================================================================

    def export_prompts_to_markdown(self, output_file: str = "prompts.md"):
        """
        Export all logged prompts to prompts.md

        This fulfills the task requirement to document all LLM interactions.

        Args:
            output_file: Output markdown file path
        """
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("# LLM Prompts Log\n\n")
            f.write("This file documents all LLM interactions used in the data cleaning pipeline.\n\n")
            f.write(f"Total prompts: {len(self.prompt_log)}\n\n")
            f.write("---\n\n")

            for i, log in enumerate(self.prompt_log, 1):
                f.write(f"## Prompt {i}\n\n")
                f.write(f"**Timestamp:** {log['timestamp']}\n\n")
                f.write(f"**Model:** {log['model']}\n\n")
                f.write(f"**Temperature:** {log['temperature']}\n\n")
                f.write(f"**Max Tokens:** {log['max_tokens']}\n\n")
                f.write("**Prompt:**\n```\n")
                f.write(log['prompt'])
                f.write("\n```\n\n")
                f.write("**Response:**\n```\n")
                f.write(log['response'])
                f.write("\n```\n\n")
                f.write("---\n\n")


# ============================================================================
# EXAMPLE USAGE (commented out - requires API key)
# ============================================================================

if __name__ == "__main__":
    print("LLM Classifier Module - Reference Implementation")
    print("="*80)
    print("\nThis module requires an Anthropic API key to run.")
    print("\nTo use:")
    print("  1. Get API key from: https://console.anthropic.com/")
    print("  2. Set environment variable: export ANTHROPIC_API_KEY='your-key'")
    print("  3. Or pass directly: LLMClassifier(api_key='your-key')")
    print("\n" + "="*80)
    print("\nExample code (uncomment to run with API key):\n")

    example_code = '''
# Initialize classifier
classifier = LLMClassifier(api_key="your-api-key-here")

# Classify device type
device_type, confidence = classifier.classify_device_type(
    device_type="",
    hostname="db-host-01",
    notes="db host"
)
print(f"Device: {device_type}, Confidence: {confidence}")

# Normalize site
site_normalized = classifier.normalize_site("BLR Campus")
print(f"Site: {site_normalized}")

# Export prompts to documentation
classifier.export_prompts_to_markdown("prompts.md")
'''

    print(example_code)
    print("\n" + "="*80)
    print("\nKey Design Decisions:")
    print("  - Temperature = 0.0 (maximum determinism, as per task requirements)")
    print("  - JSON output format (structured, easy to parse)")
    print("  - Error handling with fallbacks")
    print("  - Automatic prompt logging for documentation")
    print("  - Detailed examples in prompts (few-shot learning)")
