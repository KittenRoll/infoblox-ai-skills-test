# LLM Prompts Documentation

This document records the actual prompts used in the pipeline for LLM-based classification.

---

## Configuration

**Model:** Claude 3.5 Sonnet (`claude-3-5-sonnet-20241022`)
**Temperature:** 0.0 (deterministic, meets requirement ≤ 0.2)
**Output Format:** JSON (device_type) or plain text (site)

---

## Prompt 1: Device Type Classification

### Actual Prompt from Code

```
You are a network device classifier for IPAM systems.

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
{
  "device_type": "<one of the types above>",
  "confidence": "<high|medium|low>"
}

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
Output: {"device_type": "database_server", "confidence": "high"}

Input: device_type="server", hostname="srv-10", notes=""
Output: {"device_type": "server", "confidence": "high"}

Input: device_type="", hostname="edge-gw", notes="edge gw?"
Output: {"device_type": "gateway", "confidence": "medium"}
```

### Why This Design

**JSON output:** Structured format ensures easy parsing and validation. Reduces ambiguity in LLM responses.

**Few-shot examples:** Demonstrates expected behavior patterns, improving accuracy through in-context learning. Shows the model exactly how to handle empty fields and ambiguous cases.

**Explicit rules and patterns:** Guides the model toward consistent interpretations. The common patterns list (e.g., "db" → database_server) acts as a knowledge base for abbreviation understanding.

**Confidence scoring:** Allows downstream systems to filter or flag uncertain classifications for human review, critical for production IPAM workflows.

---

## Prompt 2: Site Name Normalization

### Actual Prompt from Code

```
You are normalizing site/location names for a network inventory system.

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
```

### Why This Design

**Simple string output:** Site normalization only needs a single string result, not structured data. This reduces token usage and simplifies parsing.

**Explicit transformation rules:** Clear step-by-step rules (lowercase, underscores, abbreviation expansion) ensure consistent behavior. The model knows exactly what transformations to apply.

**Consistency examples:** Shows multiple variations ("HQ Bldg 1" and "HQ BUILDING-1") normalizing to the same output, teaching the model to unify inconsistent formats.

---
