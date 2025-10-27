# Network Inventory Data Cleaning Pipeline

## Solution Summary

This is a complete implementation of a data cleaning pipeline for network inventory management (IPAM systems). The solution balances deterministic rules with optional LLM enhancement for maximum efficiency and accuracy.

---

## Quick Start

### Run the pipeline (basic mode - no API key needed):
```bash
python run.py
```

### Run with LLM enhancement (requires API key):
```bash
export ANTHROPIC_API_KEY='your-key-here'
python run.py --use-llm
```

### View help:
```bash
python run.py --help
```

---

## Project Structure

### Main Files

| File | Purpose |
|------|---------|
| **run.py** | Main entry point - run this to execute the pipeline |
| **process_inventory.py** | Pipeline orchestrator that coordinates all validators |
| **inventory_clean.csv** | Output: Cleaned and normalized data |
| **anomalies.json** | Output: Data quality issues report |
| **prompts.md** | Output: LLM prompts documentation (generated when using --use-llm) |

### Validator Modules

| Module | Handles |
|--------|---------|
| **ip_validator.py** | IPv4 validation, normalization, subnet CIDR, reverse PTR |
| **mac_validator.py** | MAC address validation (supports multiple formats) |
| **hostname_validator.py** | Hostname and FQDN validation |
| **owner_validator.py** | Owner/email/team extraction (regex-based) |
| **llm_classifier.py** | Device type classification and site normalization (LLM-based) |

### Documentation

| Document | Description |
|----------|-------------|
| **approach.md** | Overall design, architecture, and decision-making process |
| **cons.md** | Tradeoffs, limitations, and considerations |
| **README.md** | This file - quick start and overview |

---

## What Gets Cleaned

### Deterministic Validation (Always Active)

1. **IP Addresses**
   - Remove leading zeros: `192.168.010.005` → `192.168.10.5`
   - Validate 4 octets (0-255)
   - Generate subnet CIDR (e.g., `192.168.10.0/24`)
   - Generate reverse PTR (e.g., `5.10.168.192.in-addr.arpa`)
   - Classify as loopback, APIPA, private, public
   - Flag IPv6 for separate processing

2. **MAC Addresses**
   - Support multiple formats: `AA:BB:CC`, `AA-BB-CC`, `aabb.ccdd.eeff`
   - Normalize to uppercase colon-separated: `AA:BB:CC:DD:EE:FF`
   - Validate 12 hexadecimal characters

3. **Hostnames**
   - Lowercase normalization
   - Insert `-` between letter-digit boundaries: `HOST01` → `host-01`
   - Validate FQDN consistency

4. **Owner Information**
   - Extract email addresses
   - Extract team names from parentheses
   - Handle formats: `"name (team) email@example.com"`, `"team"`, `"email@example.com"`

### LLM Enhancement (Optional - requires --use-llm)

5. **Device Type Classification**
   - Infer from hostname + notes
   - Example: `hostname="db-host-01"`, `notes="db host"` → `"database_server"`
   - Provides confidence score (high/medium/low)

6. **Site Normalization**
   - Standardize formatting: `"BLR Campus"` → `"blr_campus"`
   - Expand abbreviations: `"HQ Bldg 1"` → `"hq_building_1"`
   - Ensure consistency across similar names

---

## Output Files

### inventory_clean.csv

Cleaned data with these fields:

**IP-related:**
- `ip`: Normalized IP address (or original if invalid)
- `ip_valid`: true/false
- `ip_version`: 4, 6, or empty
- `subnet_cidr`: Auto-generated subnet (e.g., `192.168.10.0/24`)
- `reverse_ptr`: Reverse DNS pointer

**Hostname-related:**
- `hostname`: Normalized hostname
- `hostname_valid`: true/false
- `fqdn`: Fully qualified domain name
- `fqdn_consistent`: true/false

**MAC address:**
- `mac`: Normalized MAC (AA:BB:CC:DD:EE:FF format)
- `mac_valid`: true/false

**Owner information:**
- `owner`: Original owner field
- `owner_email`: Extracted email
- `owner_team`: Extracted team

**Device type:**
- `device_type`: Normalized device type
- `device_type_confidence`: high/medium/low (if LLM used)

**Site:**
- `site`: Original site name
- `site_normalized`: Normalized site name

**Metadata:**
- `source_row_id`: Original row number
- `normalization_steps`: Processing steps applied
- `notes`: Original notes

---

### anomalies.json

Data quality report with structure:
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
  "recommended_actions": [
    "Correct octets to be within 0-255 range"
  ]
}
```

**Anomaly Types:**

**IP Issues:**
- `missing`: No IP provided
- `ipv6_detected`: IPv6 format (needs separate pipeline)
- `wrong_part_count`: Not 4 octets
- `octet_out_of_range`: Octet > 255
- `negative_octet`: Negative value
- `non_numeric`: Non-numeric characters
- `loopback_address`: 127.x.x.x in production inventory
- `apipa_address`: 169.254.x.x (DHCP failure)

**MAC Issues:**
- `non_hex_characters`: Invalid characters
- `wrong_length`: Not 12 hex characters

**Hostname Issues:**
- Invalid characters detected

**FQDN Issues:**
- `inconsistent_with_hostname`: FQDN doesn't start with hostname

---

## Processing Statistics

After running, you'll see:
```
Processing Statistics:
--------------------------------------------------------------------------------
Total records:     15
Valid IPv4:        8
Invalid IPv4:      6
IPv6 detected:     1
Valid MAC:         5
Invalid MAC:       10
Valid Hostname:    15
Invalid Hostname:  0
Anomalies found:   9
```

---

## Key Design Decisions

### Why Deterministic Rules First?

- **Speed**: 1000x faster than LLM (0.01ms vs 100ms per record)
- **Cost**: Zero cost vs ~$0.002 per LLM call
- **Reliability**: 100% reproducible results
- **Transparency**: Explicit, debuggable logic

### Why LLM for Some Fields?

- **Device Type**: Empty or ambiguous fields require semantic inference
  - Example: `notes="db host"` → Understand "db" means "database"
- **Site Normalization**: Inconsistent formatting and abbreviations
  - Example: `"HQ Bldg 1"` vs `"HQ BUILDING-1"` → Both become `"hq_building_1"`

### Why Not LLM for Owner Parsing?

- Owner data is **structured** in this dataset
- Regex handles all cases perfectly
- 1000x faster, $0 cost
- LLM reference implementation included for future use with unstructured data

---

## Testing Individual Modules

Each validator can be tested independently:

```bash
# Test IP validation
python ip_validator.py

# Test MAC validation
python mac_validator.py

# Test hostname validation
python hostname_validator.py

# Test owner parsing
python owner_validator.py

# Compare regex vs LLM owner parsing
python owner_parser_comparison.py
```

---

## Requirements

### Python Version
- Python 3.7 or higher

### Dependencies (Basic Mode)
- None! All validators use Python standard library

### Dependencies (LLM Mode)
```bash
pip install anthropic
```

### API Key (LLM Mode Only)
```bash
export ANTHROPIC_API_KEY='your-key-here'
```

Get your API key from: https://console.anthropic.com/

---

## Cost Estimates (LLM Mode)

### Model: Claude 3.5 Sonnet

**Per Record:**
- Device type classification: ~$0.002
- Site normalization: ~$0.001
- Total: ~$0.003 per record

**Dataset Costs:**
- 15 records: ~$0.045
- 1,000 records: ~$3.00
- 10,000 records: ~$30.00

**Cost Optimization:**
- Use deterministic mode when possible
- Batch processing for large datasets
- Cache results for duplicate patterns
- Consider custom ML model for very large datasets

---

## Performance

### Deterministic Mode (15 records)
- Processing time: ~1ms
- Cost: $0

### LLM Mode (15 records)
- Processing time: ~3-6 seconds
- Cost: ~$0.045

---

## Limitations and Future Work

### Current Limitations
1. **IPv6 Support**: Marked as invalid, needs dedicated pipeline
2. **Subnet CIDR**: Heuristic (/24 assumption) may be wrong for some networks
3. **No Duplicate Detection**: Same IP on multiple devices not flagged
4. **No Topology Analysis**: Subnet overlaps not detected

### Future Enhancements
1. IPv6 validator module
2. Batch LLM processing for large datasets
3. Caching for duplicate patterns
4. Custom ML model for device classification (eliminate LLM cost)
5. Network topology validation
6. Time-series change tracking

---

## File Summary

### Input
- `ai-skills-test-packet[41][54]/inventory_raw.csv` (15 records with data quality issues)

### Output
- `inventory_clean.csv` (cleaned data with all records preserved)
- `anomalies.json` (9 data quality issues identified)
- `prompts.md` (LLM prompts log, if --use-llm used)

### Code
- `run.py` (main entry point)
- `process_inventory.py` (pipeline orchestrator)
- `ip_validator.py`, `mac_validator.py`, `hostname_validator.py` (deterministic validators)
- `owner_validator.py` (regex-based owner parsing)
- `llm_classifier.py` (LLM-based classification)

### Documentation
- `README.md` (this file)
- `approach.md` (design and methodology)
- `cons.md` (tradeoffs and considerations)

---

## Support and Documentation

For detailed information:
- **Design rationale**: Read `approach.md`
- **Tradeoffs**: Read `cons.md`
- **Data quality issues**: Review `anomalies.json`
- **LLM prompts**: Check `prompts.md` (after running with --use-llm)

---

## Success Metrics

✓ All 15 records processed
✓ 8 valid IPv4 addresses normalized
✓ 9 data quality issues identified and documented
✓ 5 valid MAC addresses normalized
✓ 15 hostnames normalized
✓ Owner information extracted (email + team)
✓ Zero data loss (all invalid records preserved)
✓ Comprehensive anomaly reporting
✓ Optional LLM enhancement for ambiguous fields

---

## Conclusion

This pipeline demonstrates a pragmatic approach to data cleaning:
- **Fast**: Deterministic rules process 15 records in ~1ms
- **Accurate**: LLM enhancement where rules are insufficient
- **Transparent**: All decisions logged and documented
- **Production-ready**: Error handling, anomaly reporting, data preservation
- **Cost-effective**: Minimal LLM usage, optional enhancement
- **Maintainable**: Modular architecture, clear separation of concerns

Ready for small-to-medium datasets (1-10,000 records) with a clear path to scale.
