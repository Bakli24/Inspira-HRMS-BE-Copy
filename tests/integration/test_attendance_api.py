#!/usr/bin/env python3
"""
Test script to directly test the attendance report API
"""

import requests
import json

def test_attendance_api():
    \"\"\"Test the attendance report API directly\"\"\"
    
    base_url = \"http://localhost:8000\"
    endpoint = \"/api/v1/api/attendance/report\"
    
    # Test parameters from your original request
    params = {
        \"month\": 7,  # July (but remember it might be 0-based, so this could be August)\n        \"year\": 2025,\n        \"page\": 1,\n        \"limit\": 50,\n        \"search\": \"IEIPL3221\"\n    }\n    \n    print(f\"Testing API endpoint: {base_url}{endpoint}\")\n    print(f\"Parameters: {json.dumps(params, indent=2)}\")\n    \n    try:\n        # You'll need to add authentication headers here\n        headers = {\n            \"Content-Type\": \"application/json\",\n            # Add your authentication token here\n            # \"Authorization\": \"Bearer YOUR_TOKEN\"\n        }\n        \n        response = requests.get(\n            f\"{base_url}{endpoint}\",\n            params=params,\n            headers=headers,\n            timeout=30\n        )\n        \n        print(f\"\\nResponse Status: {response.status_code}\")\n        \n        if response.status_code == 200:\n            data = response.json()\n            print(f\"\\nResponse Data:\")\n            print(json.dumps(data, indent=2, default=str))\n            \n            # Analyze the response\n            if \"data\" in data:\n                report_data = data[\"data\"]\n                employees = report_data.get(\"employees\", [])\n                print(f\"\\n=== Analysis ====\")\n                print(f\"Total employees in response: {len(employees)}\")\n                \n                if employees:\n                    for emp in employees:\n                        print(f\"Employee: {emp.get('empCode')} - {emp.get('empName')}\")\n                        attendance_data = emp.get(\"attendance_data\", {})\n                        print(f\"  Attendance data entries: {len(attendance_data)}\")\n                        if attendance_data:\n                            print(f\"  Sample attendance: {dict(list(attendance_data.items())[:5])}\")\n                else:\n                    print(\"No employees found in response\")\n                    \n                pagination = report_data.get(\"pagination\", {})\n                print(f\"\\nPagination: {pagination}\")\n                \n        else:\n            print(f\"\\nError Response:\")\n            print(response.text)\n            \n    except requests.exceptions.RequestException as e:\n        print(f\"\\nRequest failed: {e}\")\n    except json.JSONDecodeError as e:\n        print(f\"\\nJSON decode error: {e}\")\n        print(f\"Raw response: {response.text}\")\n\nif __name__ == \"__main__\":\n    test_attendance_api()
