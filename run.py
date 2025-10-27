#!/usr/bin/env python3
"""
Network Inventory Data Cleaning Pipeline - Main Entry Point

This is the main executable script for the data cleaning pipeline.

Usage:
    python run.py                    # Run with deterministic rules only
    python run.py --use-llm          # Run with LLM enhancement (requires API key)
    python run.py --help             # Show this help message

Requirements:
    - Python 3.7+
    - For LLM mode: anthropic package (pip install anthropic)
    - For LLM mode: ANTHROPIC_API_KEY environment variable

Outputs:
    - inventory_clean.csv: Cleaned and normalized inventory data
    - anomalies.json: Data quality issues report
    - prompts.md: LLM prompts log (if --use-llm is used)

Documentation:
    - approach.md: Overall design and methodology
    - cons.md: Tradeoffs and considerations
    - README.md: Getting started guide
"""

import sys
from pathlib import Path


def show_help():
    """Display help message"""
    print(__doc__)
    print("\n" + "="*80)
    print("QUICK START:")
    print("="*80)
    print("\n1. Basic mode (no API key needed):")
    print("   python run.py")
    print("\n2. LLM-enhanced mode (requires API key):")
    print("   export ANTHROPIC_API_KEY='your-key-here'")
    print("   python run.py --use-llm")
    print("\n" + "="*80)
    sys.exit(0)


def main():
    """Main entry point"""
    # Check for help flag
    if "--help" in sys.argv or "-h" in sys.argv:
        show_help()

    print("="*80)
    print("Network Inventory Data Cleaning Pipeline")
    print("="*80)
    print()

    # Check that we're in the right directory
    HERE = Path(__file__).parent
    required_files = [
        "process_inventory.py",
        "ip_validator.py",
        "mac_validator.py",
        "hostname_validator.py",
        "owner_validator.py",
        "llm_classifier.py"
    ]

    missing_files = [f for f in required_files if not (HERE / f).exists()]

    if missing_files:
        print("ERROR: Missing required files:")
        for f in missing_files:
            print(f"  - {f}")
        print("\nPlease ensure all validator modules are in the same directory.")
        sys.exit(1)

    # Check for input data
    input_csv = HERE / "ai-skills-test-packet[41][54]" / "inventory_raw.csv"
    if not input_csv.exists():
        print(f"ERROR: Input file not found: {input_csv}")
        print("\nPlease ensure inventory_raw.csv is in the correct location.")
        sys.exit(1)

    print("[OK] All required files found")
    print(f"[OK] Input data: {input_csv.name}")
    print()

    # Import and run the main processor
    try:
        # Import the main module
        import process_inventory

        print("Starting data cleaning pipeline...")
        print()

        # Run the main function
        process_inventory.main()

        print("\n" + "="*80)
        print("Pipeline completed successfully!")
        print("="*80)
        print("\nGenerated files:")
        print("  - inventory_clean.csv: Cleaned inventory data")
        print("  - anomalies.json: Data quality issues")

        if "--use-llm" in sys.argv:
            print("  - prompts.md: LLM prompts documentation")

        print("\nNext steps:")
        print("  1. Review anomalies.json for data quality issues")
        print("  2. Check inventory_clean.csv for cleaned data")
        print("  3. Read approach.md for design details")
        print("  4. Read cons.md for tradeoffs and limitations")
        print()

    except KeyboardInterrupt:
        print("\n\nPipeline interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nERROR: Pipeline failed: {e}")
        print("\nFor debugging, you can run the modules individually:")
        print("  python ip_validator.py        # Test IP validation")
        print("  python mac_validator.py       # Test MAC validation")
        print("  python hostname_validator.py  # Test hostname validation")
        print("  python owner_validator.py     # Test owner parsing")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
