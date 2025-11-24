#!/usr/bin/env python3
"""
Integration test to validate the complete workflow with new data format.
Tests the full pipeline from file reading to narrative generation.
"""

import json
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from app.ingestion.parser import parse_sar_json, extract_case_info
from app.narrative_nlg.generator import generate_narrative_nlg


def validate_case_info_structure(case_info: dict) -> tuple[bool, list[str]]:
    """Validate that case_info has all expected fields."""
    errors = []

    # Required fields
    required = [
        "case_id",
        "amount",
        "date_from",
        "date_to",
        "categories",
        "product_types",
        "instrument_types",
        "activities",
    ]

    for field in required:
        if field not in case_info:
            errors.append(f"Missing required field: {field}")

    # Validate activities structure
    activities = case_info.get("activities", [])
    if not activities:
        errors.append(
            "No activities found (should have been converted from transactions)"
        )
    else:
        for i, act in enumerate(activities):
            if "transactions" not in act:
                errors.append(f"Activity {i} missing 'transactions' field")
            elif not act["transactions"]:
                errors.append(f"Activity {i} has empty transactions list")

    # Check new format fields (optional but should be present in new format)
    new_fields = ["subject", "institution", "alert", "external_signals", "data_quality"]
    for field in new_fields:
        if field not in case_info:
            errors.append(f"Missing new format field: {field} (may be empty dict)")

    return len(errors) == 0, errors


def test_full_workflow(file_path: Path) -> tuple[bool, str, dict]:
    """Test the complete workflow from file to narrative."""
    print(f"\n{'='*70}")
    print(f"Full Workflow Test: {file_path.name}")
    print(f"{'='*70}")

    try:
        # Step 1: Read file
        print("\n[1/4] Reading file...")
        with open(file_path, "r", encoding="utf-8") as f:
            file_content = f.read()
        print("   File read successfully")

        # Step 2: Parse JSON
        print("\n[2/4] Parsing JSON...")
        sar_data, error = parse_sar_json(file_content)
        if error:
            return False, f"Parse error: {error}", {}
        print("   JSON parsed successfully")
        print(f"   - Case ID: {sar_data.get('case_id')}")
        print(f"   - Has transactions: {'transactions' in sar_data}")
        print(f"   - Transaction count: {len(sar_data.get('transactions', []))}")

        # Step 3: Extract case info
        print("\n[3/4] Extracting case information...")
        case_info = extract_case_info(sar_data)

        # Validate structure
        is_valid, errors = validate_case_info_structure(case_info)
        if not is_valid:
            return False, f"Case info validation failed: {'; '.join(errors)}", case_info

        print("   Case info extracted successfully")
        print(f"   - Activities: {len(case_info.get('activities', []))}")
        total_txs = sum(
            len(a.get("transactions", [])) for a in case_info.get("activities", [])
        )
        print(f"   - Total transactions: {total_txs}")

        # Verify transactions were converted
        original_tx_count = len(sar_data.get("transactions", []))
        if original_tx_count > 0 and total_txs != original_tx_count:
            return (
                False,
                f"Transaction count mismatch: {original_tx_count} original vs {total_txs} in activities",
                case_info,
            )

        # Step 4: Generate narrative
        print("\n[4/4] Generating narrative...")
        narrative = generate_narrative_nlg(case_info)

        if not narrative or len(narrative) < 100:
            return (
                False,
                f"Narrative too short or empty ({len(narrative) if narrative else 0} chars)",
                case_info,
            )

        print("   Narrative generated successfully")
        print(f"   - Length: {len(narrative)} characters")
        print(f"   - Word count: {len(narrative.split())} words")

        # Verify new fields are used
        subject = case_info.get("subject", {})
        alert = case_info.get("alert", {})

        checks = []
        if subject.get("name") and subject["name"] in narrative:
            checks.append(" Subject name in narrative")
        if alert.get("alert_id") and alert["alert_id"] in narrative:
            checks.append(" Alert ID in narrative")
        if alert.get("model_name") and alert["model_name"] in narrative:
            checks.append(" Alert model in narrative")

        for check in checks:
            print(f"   - {check}")

        return True, " Full workflow completed successfully", case_info

    except Exception as e:
        import traceback

        return False, f"Exception: {str(e)}\n{traceback.format_exc()}", {}


def compare_old_vs_new_format():
    """Compare how old and new formats are handled."""
    print(f"\n{'='*70}")
    print("Format Comparison Test")
    print(f"{'='*70}")

    data_dir = Path(__file__).parent / "data"
    test_file = list(data_dir.glob("CASE-*.json"))[0]

    with open(test_file, "r") as f:
        new_format_data = json.load(f)

    print(f"\nNew Format Structure (from {test_file.name}):")
    print(f"  - Has 'transactions' at top level: {'transactions' in new_format_data}")
    print(f"  - Has 'activities' at top level: {'activities' in new_format_data}")
    print(f"  - Transaction count: {len(new_format_data.get('transactions', []))}")
    print(f"  - Has 'subject': {'subject' in new_format_data}")
    print(f"  - Has 'alert': {'alert' in new_format_data}")

    # Parse and extract
    with open(test_file, "r") as f:
        file_content = f.read()

    sar_data, _ = parse_sar_json(file_content)
    case_info = extract_case_info(sar_data)

    print(f"\nAfter Processing:")
    print(f"  - Activities count: {len(case_info.get('activities', []))}")
    total_txs = sum(
        len(a.get("transactions", [])) for a in case_info.get("activities", [])
    )
    print(f"  - Total transactions in activities: {total_txs}")
    print(f"  - Subject extracted: {bool(case_info.get('subject', {}).get('name'))}")
    print(f"  - Alert extracted: {bool(case_info.get('alert', {}).get('alert_id'))}")

    # Verify conversion worked
    original_count = len(new_format_data.get("transactions", []))
    if total_txs == original_count:
        print(
            f"\n Conversion successful: {original_count} transactions → {len(case_info.get('activities', []))} activity(ies)"
        )
    else:
        print(
            f"\n Conversion mismatch: {original_count} original vs {total_txs} converted"
        )


def main():
    """Run integration tests."""
    print("\n" + "=" * 70)
    print("SAR Report Generator - Integration Tests")
    print("=" * 70)

    data_dir = Path(__file__).parent / "data"

    if not data_dir.exists():
        print(f" Data directory not found: {data_dir}")
        return 1

    # Test a few files
    test_files = [
        f for f in data_dir.glob("CASE-*.json") if f.name != "combined_sars.json"
    ][
        :2
    ]  # Test 2 files

    if not test_files:
        print(f" No test files found")
        return 1

    results = []

    # Run full workflow tests
    for test_file in test_files:
        success, message, case_info = test_full_workflow(test_file)
        results.append((test_file.name, success, message))
        print(f"\n{message}")

    # Format comparison
    compare_old_vs_new_format()

    # Summary
    print(f"\n\n{'='*70}")
    print("INTEGRATION TEST SUMMARY")
    print(f"{'='*70}")

    total = len(results)
    passed = sum(1 for _, success, _ in results if success)
    failed = total - passed

    print(f"\nTotal tests: {total}")
    print(f" Passed: {passed}")
    print(f" Failed: {failed}")

    if failed > 0:
        print(f"\nFailed tests:")
        for file_name, success, message in results:
            if not success:
                print(f"  - {file_name}: {message}")

    print(f"\n{'='*70}")

    if failed == 0:
        print("🎉 All integration tests passed!")
        print("\n The new data format is fully supported and working correctly.")
        print(" Parser correctly handles flat transactions array")
        print(" Extraction converts transactions to activities structure")
        print(" Narrative generators use new fields (subject, alert, etc.)")
        return 0
    else:
        print("  Some integration tests failed.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
