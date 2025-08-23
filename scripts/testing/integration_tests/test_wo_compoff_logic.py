#!/usr/bin/env python3
"""
Test script to verify the corrected comp-off logic - only WO shifts should trigger comp-off.
"""

from src.services.compoff_service import get_work_type


def test_compoff_logic():
    """Test the comp-off eligibility logic"""

    print("Testing comp-off eligibility logic:")
    print("BUSINESS RULE: Only WO shifts from roster should trigger comp-off\n")

    # Test cases
    test_cases = [
        {
            "name": "Regular weekday",
            "is_weekend": False,
            "is_roster_week_off": False,
            "is_wo_shift": False,
            "expected": "REGULAR",
            "should_create_compoff": False,
        },
        {
            "name": "Weekend (Saturday/Sunday) - NOT WO",
            "is_weekend": True,
            "is_roster_week_off": False,
            "is_wo_shift": False,
            "expected": "REGULAR",
            "should_create_compoff": False,
        },
        {
            "name": "Roster week-off - NOT WO",
            "is_weekend": False,
            "is_roster_week_off": True,
            "is_wo_shift": False,
            "expected": "REGULAR",
            "should_create_compoff": False,
        },
        {
            "name": "WO shift on weekday",
            "is_weekend": False,
            "is_roster_week_off": False,
            "is_wo_shift": True,
            "expected": "WO_SHIFT",
            "should_create_compoff": True,
        },
        {
            "name": "WO shift on weekend",
            "is_weekend": True,
            "is_roster_week_off": False,
            "is_wo_shift": True,
            "expected": "WO_SHIFT",
            "should_create_compoff": True,
        },
        {
            "name": "WO shift on roster week-off",
            "is_weekend": False,
            "is_roster_week_off": True,
            "is_wo_shift": True,
            "expected": "WO_SHIFT",
            "should_create_compoff": True,
        },
    ]

    all_passed = True

    for i, test in enumerate(test_cases, 1):
        work_type = get_work_type(
            test["is_weekend"], test["is_roster_week_off"], test["is_wo_shift"]
        )
        should_create = work_type != "REGULAR"

        status = (
            "PASS"
            if work_type == test["expected"] and should_create == test["should_create_compoff"]
            else "FAIL"
        )
        if status == "FAIL":
            all_passed = False

        print(f"{i}. {test['name']}: {status}")
        print(
            f"   Weekend: {test['is_weekend']}, Week-off: {test['is_roster_week_off']}, WO: {test['is_wo_shift']}"
        )
        print(f"   Expected: {test['expected']}, Got: {work_type}")
        print(f"   Expected comp-off: {test['should_create_compoff']}, Got: {should_create}")
        print()

    print("=" * 50)
    if all_passed:
        print("✅ ALL TESTS PASSED - Comp-off logic is correct!")
        print("Only WO shifts will trigger comp-off creation.")
    else:
        print("❌ SOME TESTS FAILED - Please check the logic!")
    print("=" * 50)


if __name__ == "__main__":
    test_compoff_logic()
