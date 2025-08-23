#!/usr/bin/env python3
"""
Test script to directly test the attendance report API
"""

import json

import requests


def test_attendance_api():
    """Test the attendance report API directly"""

    base_url = "http://localhost:8000"
    endpoint = "/api/v1/api/attendance/report"

    # Test parameters from your original request
    params = {
        "month": 7,  # July (but remember it might be 0-based, so this could be August)
        "year": 2025,
        "page": 1,
        "limit": 50,
        "search": "IEIPL3221",
    }

    print(f"Testing API endpoint: {base_url}{endpoint}")
    print(f"Parameters: {json.dumps(params, indent=2)}")

    try:
        # You'll need to add authentication headers here
        headers = {
            "Content-Type": "application/json",
            # Add your authentication token here
            # "Authorization": "Bearer YOUR_TOKEN"
        }

        response = requests.get(f"{base_url}{endpoint}", params=params, headers=headers, timeout=30)

        print(f"\nResponse Status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print("\nResponse Data:")
            print(json.dumps(data, indent=2, default=str))

            # Analyze the response
            if "data" in data:
                report_data = data["data"]
                employees = report_data.get("employees", [])
                print("\n=== Analysis ====")
                print(f"Total employees in response: {len(employees)}")

                if employees:
                    for emp in employees:
                        print(f"Employee: {emp.get('empCode')} - {emp.get('empName')}")
                        attendance_data = emp.get("attendance_data", {})
                        print(f"  Attendance data entries: {len(attendance_data)}")
                        if attendance_data:
                            print(f"  Sample attendance: {dict(list(attendance_data.items())[:5])}")
                else:
                    print("No employees found in response")

                pagination = report_data.get("pagination", {})
                print(f"\nPagination: {pagination}")

        else:
            print("\nError Response:")
            print(response.text)

    except requests.exceptions.RequestException as e:
        print(f"\nRequest failed: {e}")
    except json.JSONDecodeError as e:
        print(f"\nJSON decode error: {e}")
        print(f"Raw response: {response.text}")


if __name__ == "__main__":
    test_attendance_api()
