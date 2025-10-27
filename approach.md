# Data Cleaning Approach - Network Inventory System

## Overview

This document describes the approach and methodology used to clean and normalize network inventory data for an IPAM (IP Address Management) system.

## Core Philosophy: Deterministic Rules First, LLM Second

The data cleaning pipeline follows a **layered validation approach**:

1. **Deterministic Rules (Primary)**: Use regex, parsing, and validation logic wherever data is structured
2. **LLM Classification (Secondary)**: Use AI only for ambiguous, semantic, or unstructured fields
3. **Error Preservation**: Never delete invalid records - mark them and report anomalies

This approach balances:

- **Speed**: Deterministic rules are 1000x+ faster than LLM API calls
- **Cost**: Minimize API usage to only where truly needed
- **Reliability**: Deterministic rules are 100% reproducible
- **Intelligence**: LLM handles cases where rules would be brittle or complex

---

## Architecture

### Module Structure

```
infobloxTest/
├── process_inventory.py          # Main orchestrator
├── ip_validator.py                # IPv4 validation & normalization
├── mac_validator.py               # MAC address validation
├── hostname_validator.py          # Hostname & FQDN validation
├── owner_validator.py             # Owner field parsing (regex)
├── llm_classifier.py              # LLM-based classification (optional)
├── inventory_raw.csv              # Input data
├── inventory_clean.csv            # Output data
├── anomalies.json                 # Data quality report
└── prompts.md                     # LLM prompt documentation (if used)
```

### Data Flow

```
Input CSV → Validators → Normalization → Output CSV
                ↓
           Anomaly Detection → anomalies.json
                ↓
           LLM Classification (optional) → prompts.md
```

---

## Field-by-Field Processing Strategy

### 1. IP Address (`ip` field)

**Validation Approach: Deterministic Rules**

**Rules:**

- Trim whitespace
- Validate 4 octets in dotted-decimal notation
- Check each octet is 0-255
- Remove leading zeros: `192.168.010.005` → `192.168.10.5`
- Detect IPv6 and mark as invalid (separate pipeline needed)

**Derived Fields:**

- `ip_valid`: boolean (true/false)
- `ip_version`: 4, 6, or empty
- `subnet_cidr`: Auto-generated for private IPs (e.g., `192.168.10.0/24`)
- `reverse_ptr`: Reverse DNS pointer (e.g., `5.10.168.192.in-addr.arpa`)

**Why Deterministic:**

- IP validation has strict rules (RFC 791)
- Leading zero removal is algorithmic
- Classification is based on defined ranges
- No semantic interpretation needed

**Implementation:** `ip_validator.py`

---

### 2. MAC Address (`mac` field)

**Validation Approach: Deterministic Rules**

**Rules:**

- Support multiple formats:
  - Colon-separated: `AA:BB:CC:DD:EE:FF`
  - Dash-separated: `AA-BB-CC-DD-EE-FF`
  - Cisco format: `aabb.ccdd.eeff`
  - No separator: `AABBCCDDEEFF`
- Normalize to uppercase colon-separated: `AA:BB:CC:DD:EE:FF`
- Validate exactly 12 hexadecimal characters

**Derived Fields:**

- `mac_valid`: boolean (true/false)

**Why Deterministic:**

- MAC format is strictly defined (6 bytes = 12 hex chars)
- Normalization is simple string manipulation
- No ambiguity in validation

**Implementation:** `mac_validator.py`

---

### 3. Hostname & FQDN (`hostname`, `fqdn` fields)

**Validation Approach: Deterministic Rules**

**Rules for Hostname:**

- Convert to lowercase
- Insert `-` between letter-digit boundaries (e.g., `HOST01` → `host-01`)
- Keep existing `-` separators unchanged
- Validate only alphanumeric + hyphens allowed

**Rules for FQDN:**

- Check if FQDN starts with hostname
- Flag inconsistencies as anomalies

**Derived Fields:**

- `hostname_valid`: boolean (true/false)
- `fqdn_consistent`: boolean (true/false)

**Why Deterministic:**

- Hostname format is well-defined (RFC 952, RFC 1123)
- Normalization rules are simple and consistent
- FQDN consistency is a string prefix check

**Implementation:** `hostname_validator.py`

---

### 4. Owner Information (`owner` field)

**Validation Approach: Deterministic Rules (Regex)**

**Pattern Matching:**

- Format 1: `"name (team) email@example.com"` → Extract email + team
- Format 2: `"email@example.com"` → Extract email only
- Format 3: `"team_name"` → Extract team only
- Format 4: Empty → Both empty

**Derived Fields:**

- `owner_email`: Extracted email (lowercase)
- `owner_team`: Extracted team name (lowercase)

**Why Deterministic:**

- Owner data in this dataset is **structured and predictable**
- Regex can handle all observed patterns
- 1000x faster than LLM
- No API cost
- 100% reproducible

**Alternative:** `llm_classifier.py` includes LLM-based owner parsing as a **reference implementation** for future use with less structured data.

**Implementation:** `owner_validator.py` (production), `llm_classifier.py` (reference)

---

### 5. Device Type (`device_type` field)

**Validation Approach: LLM Classification**

**Why LLM is Needed:**

- Device type field is often **empty** or **ambiguous**
- Need to infer from contextual clues:
  - Hostname: `db-host-01` → "database_server"
  - Notes: `"edge gw?"` → "gateway"
  - Notes: `"db host"` → "database_server"
- Requires **semantic understanding**
- Deterministic rules would be brittle (too many edge cases)

**LLM Approach:**

- Model: `claude-3-5-sonnet-20241022`
- Temperature: `0.0` (maximum determinism)
- Input: device_type, hostname, notes
- Output: JSON with `device_type` and `confidence` (high/medium/low)

**Valid Device Types:**

- server, database_server, web_server, application_server
- switch, router, gateway, firewall
- printer, iot_device, camera, access_point
- storage, other

**Fallback:**

- If LLM unavailable: Use raw device_type (lowercase) or "other"
- If API error: Use raw value with confidence="low"

**Derived Fields:**

- `device_type`: Normalized type
- `device_type_confidence`: high/medium/low

**Implementation:** `llm_classifier.py:classify_device_type()`

---

### 6. Site/Location (`site` field)

**Validation Approach: LLM Normalization**

**Why LLM is Useful:**

- Inconsistent formatting:
  - `"BLR Campus"` vs `"BLR campus"` vs `"blr campus"`
  - `"HQ Bldg 1"` vs `"HQ BUILDING-1"` vs `"HQ Building 1"`
- Abbreviation expansion:
  - `"Bldg"` → `"building"`
  - `"Lab-1"` → `"lab_1"`
- Requires understanding of synonyms and conventions

**LLM Approach:**

- Model: `claude-3-5-sonnet-20241022`
- Temperature: `0.0` (deterministic)
- Rules:
  - Convert to lowercase
  - Replace spaces with underscores
  - Expand common abbreviations
  - Be consistent across similar names

**Examples:**

- `"BLR Campus"` → `"blr_campus"`
- `"HQ Bldg 1"` → `"hq_building_1"`
- `"Lab-1"` → `"lab_1"`

**Fallback:**

- If LLM unavailable: Simple normalization (lowercase + replace spaces/hyphens with underscores)

**Derived Fields:**

- `site_normalized`: Normalized site name

**Implementation:** `llm_classifier.py:normalize_site()`

---

## Anomaly Reporting

### Philosophy: Preserve, Don't Delete

IPAM systems require **data quality visibility** for:

- Manual review and correction
- Understanding data issues at scale
- Tracking remediation over time

**Anomaly Structure:**

```json
{
  "source_row_id": "2",
  "issues": [
    {
      "field": "ip",
      "type": "octet_out_of_range",
      "value": "10.0.1.300"
    }
  ],
  "recommended_actions": ["Correct octets to be within 0-255 range"]
}
```

### Anomaly Types

**IP Address Issues:**

- `missing`: No IP provided
- `ipv6_detected`: IPv6 format (needs separate pipeline)
- `wrong_part_count`: Not 4 octets
- `octet_out_of_range`: Octet > 255
- `negative_octet`: Negative value
- `non_numeric`: Non-numeric characters
- `loopback_address`: 127.x.x.x in production inventory
- `apipa_address`: 169.254.x.x (DHCP failure)
- `possible_network_or_broadcast`: .0 or .255 octets

**MAC Address Issues:**

- `non_hex_characters`: Invalid characters
- `wrong_length`: Not 12 hex characters

**Hostname Issues:**

- Invalid characters detected

**FQDN Issues:**

- `inconsistent_with_hostname`: FQDN doesn't start with hostname

---

## LLM Integration Details

### API Configuration

**Model:** `claude-3-5-sonnet-20241022`

- Latest Sonnet model (high quality, fast)

**Temperature:** `0.0`

- Deterministic output (task requirement: ≤ 0.2)
- Same input → same output (critical for data pipelines)

**Max Tokens:**

- Device classification: 100 tokens
- Site normalization: 50 tokens
- Minimizes cost and latency

## Pipeline Execution Modes

### Mode 1: Deterministic-Only (Default)

**Usage:**

```bash
python process_inventory.py
```

**Behavior:**

- All validation uses deterministic rules
- device_type: Simple lowercase normalization
- site: Simple underscore normalization
- No API calls, no cost, instant execution

**Use Cases:**

- Testing and development
- When API key is unavailable
- When speed is critical

---

### Mode 2: LLM-Enhanced

**Usage:**

```bash
export ANTHROPIC_API_KEY="your-key-here"
python process_inventory.py --use-llm
```

**Behavior:**

- All validation uses deterministic rules
- device_type: LLM classification with confidence scoring
- site: LLM normalization with semantic understanding
- API calls logged to prompts.md

**Use Cases:**

- Production data cleaning with high accuracy requirements
- When semantic understanding is needed
- When budget allows for API costs

---

## Error Handling Strategy

### Graceful Degradation

1. **LLM Unavailable**: Fall back to simple normalization
2. **API Error**: Retry once, then use fallback
3. **Invalid Data**: Mark as invalid, preserve original, log anomaly
4. **Missing Fields**: Treat as empty string, continue processing

### Never Fail Silently

- All errors logged to console
- Anomalies recorded in anomalies.json
- Statistics printed at end of run
- Invalid records preserved in output CSV

---

## Design Decisions Summary

| Field       | Approach              | Rationale                                    |
| ----------- | --------------------- | -------------------------------------------- |
| IP Address  | Deterministic         | Strict RFC rules, no ambiguity               |
| MAC Address | Deterministic         | Fixed format, simple normalization           |
| Hostname    | Deterministic         | Clear rules, pattern-based                   |
| FQDN        | Deterministic         | String prefix matching                       |
| Owner       | Deterministic (Regex) | Data is structured, regex sufficient         |
| Device Type | **LLM**               | Empty/ambiguous, needs semantic inference    |
| Site        | **LLM**               | Inconsistent formatting, needs normalization |
