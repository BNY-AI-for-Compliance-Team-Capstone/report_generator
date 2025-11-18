#!/usr/bin/env python3
"""
Test script to validate the new data format support.
Tests parsing, extraction, and narrative generation.
"""

import json
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from app.ingestion.parser import parse_sar_json, extract_case_info
from app.narrative_nlg.generator import generate_narrative_nlg


def test_parser(file_path: Path) -> tuple[bool, str]:
    """Test parsing a new format JSON file."""
    print(f"\n{'='*60}")
    print(f"Testing Parser: {file_path.name}")
    print(f"{'='*60}")

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            file_content = f.read()

        # Test parsing
        sar_data, error = parse_sar_json(file_content)

        if error:
            return False, f" Parse Error: {error}"

        if not sar_data:
            return False, " Parse returned None without error"

        print(f" JSON parsed successfully")
        print(f"   - Case ID: {sar_data.get('case_id', 'N/A')}")
        print(
            f"   - Has SuspiciousActivityInformation: {'SuspiciousActivityInformation' in sar_data}"
        )
        print(f"   - Has transactions: {'transactions' in sar_data}")
        print(f"   - Has activities: {'activities' in sar_data}")
        print(f"   - Has subject: {'subject' in sar_data}")
        print(f"   - Has alert: {'alert' in sar_data}")
        print(f"   - Has institution: {'institution' in sar_data}")

        return True, "Parser test passed"

    except Exception as e:
        return False, f" Exception: {str(e)}"


def test_extraction(file_path: Path) -> tuple[bool, str]:
    """Test case info extraction."""
    print(f"\n{'='*60}")
    print(f"Testing Extraction: {file_path.name}")
    print(f"{'='*60}")

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            file_content = f.read()

        sar_data, error = parse_sar_json(file_content)
        if error:
            return False, f" Cannot test extraction: {error}"

        # Extract case info
        case_info = extract_case_info(sar_data)

        # Validate required fields
        required_fields = [
            "case_id",
            "amount",
            "date_from",
            "date_to",
            "categories",
            "product_types",
            "instrument_types",
            "activities",
        ]

        missing = [f for f in required_fields if f not in case_info]
        if missing:
            return False, f" Missing required fields: {', '.join(missing)}"

        print(f" Case info extracted successfully")
        print(f"   - Case ID: {case_info.get('case_id')}")
        print(f"   - Amount: ${case_info.get('amount', 0):,.2f}")
        print(
            f"   - Date Range: {case_info.get('date_from')} to {case_info.get('date_to')}"
        )
        print(
            f"   - Categories: {len([k for k, v in case_info.get('categories', {}).items() if v])} active"
        )
        print(f"   - Activities: {len(case_info.get('activities', []))}")

        # Check new format fields
        new_fields = [
            "subject",
            "institution",
            "alert",
            "external_signals",
            "data_quality",
        ]
        present_fields = [f for f in new_fields if case_info.get(f)]

        print(
            f"   - New format fields present: {', '.join(present_fields) if present_fields else 'None'}"
        )

        # Validate activities structure (should be converted from flat transactions)
        activities = case_info.get("activities", [])
        if not activities:
            return (
                False,
                " No activities extracted (should have been converted from transactions)",
            )

        total_transactions = sum(len(act.get("transactions", [])) for act in activities)
        print(f"   - Total transactions: {total_transactions}")

        # Check if subject info is extracted
        subject = case_info.get("subject", {})
        if subject:
            print(
                f"   - Subject: {subject.get('name', 'N/A')} ({subject.get('type', 'N/A')})"
            )

        # Check if alert info is extracted
        alert = case_info.get("alert", {})
        if alert:
            print(
                f"   - Alert: {alert.get('alert_id', 'N/A')} - {alert.get('model_name', 'N/A')}"
            )

        return True, " Extraction test passed"

    except Exception as e:
        import traceback

        return False, f" Exception: {str(e)}\n{traceback.format_exc()}"


def test_nlg_generation(file_path: Path) -> tuple[bool, str]:
    """Test NLG narrative generation."""
    print(f"\n{'='*60}")
    print(f"Testing NLG Generation: {file_path.name}")
    print(f"{'='*60}")

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            file_content = f.read()

        sar_data, error = parse_sar_json(file_content)
        if error:
            return False, f" Cannot test NLG: {error}"

        case_info = extract_case_info(sar_data)

        # Generate narrative
        narrative = generate_narrative_nlg(case_info)

        if not narrative:
            return False, " Generated narrative is empty"

        if len(narrative) < 100:
            return False, f" Generated narrative too short ({len(narrative)} chars)"

        # Check for required sections
        required_sections = ["INTRODUCTION", "BODY", "CONCLUSION"]
        narrative_upper = narrative.upper()
        missing_sections = [s for s in required_sections if s not in narrative_upper]

        if missing_sections:
            return False, f" Missing sections: {', '.join(missing_sections)}"

        print(f" Narrative generated successfully")
        print(f"   - Length: {len(narrative)} characters")
        print(f"   - Word count: {len(narrative.split())} words")

        # Check if new fields are included
        subject = case_info.get("subject", {})
        alert = case_info.get("alert", {})

        checks = []
        if subject.get("name"):
            if subject["name"] in narrative:
                checks.append(" Subject name included")
            else:
                checks.append("  Subject name not found in narrative")

        if alert.get("alert_id"):
            if alert["alert_id"] in narrative:
                checks.append(" Alert ID included")
            else:
                checks.append("⚠️  Alert ID not found in narrative")

        if alert.get("model_name"):
            if alert["model_name"] in narrative:
                checks.append(" Alert model included")
            else:
                checks.append("⚠️  Alert model not found in narrative")

        for check in checks:
            print(f"   - {check}")

        # Show first 300 characters
        print(f"\n   Preview (first 300 chars):")
        print(f"   {narrative[:300]}...")

        return True, "✅ NLG generation test passed"

    except Exception as e:
        import traceback

        return False, f"❌ Exception: {str(e)}\n{traceback.format_exc()}"


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("SAR Report Generator - New Format Validation Tests")
    print("=" * 60)

    # Find test files
    data_dir = Path(__file__).parent / "data"

    if not data_dir.exists():
        print(f"❌ Data directory not found: {data_dir}")
        return

    # Get a few test files (skip combined_sars.json)
    test_files = [
        f for f in data_dir.glob("CASE-*.json") if f.name != "combined_sars.json"
    ][
        :3
    ]  # Test first 3 files

    if not test_files:
        print(f"❌ No test files found in {data_dir}")
        return

    print(f"\nFound {len(test_files)} test file(s)")

    results = []

    # Run tests on each file
    for test_file in test_files:
        print(f"\n\n{'#'*60}")
        print(f"Testing file: {test_file.name}")
        print(f"{'#'*60}")

        # Test 1: Parser
        success, message = test_parser(test_file)
        results.append(("Parser", test_file.name, success, message))
        print(message)

        if not success:
            continue  # Skip remaining tests if parser fails

        # Test 2: Extraction
        success, message = test_extraction(test_file)
        results.append(("Extraction", test_file.name, success, message))
        print(message)

        if not success:
            continue  # Skip remaining tests if extraction fails

        # Test 3: NLG Generation
        success, message = test_nlg_generation(test_file)
        results.append(("NLG Generation", test_file.name, success, message))
        print(message)

    # Summary
    print(f"\n\n{'='*60}")
    print("TEST SUMMARY")
    print(f"{'='*60}")

    total = len(results)
    passed = sum(1 for _, _, success, _ in results if success)
    failed = total - passed

    print(f"\nTotal tests: {total}")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")

    if failed > 0:
        print(f"\nFailed tests:")
        for test_name, file_name, success, message in results:
            if not success:
                print(f"  - {test_name} ({file_name}): {message}")

    print(f"\n{'='*60}")

    if failed == 0:
        print("🎉 All tests passed! The new format is working correctly.")
        return 0
    else:
        print("⚠️  Some tests failed. Please review the errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
