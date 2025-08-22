"""
Test script to verify attendance report API
"""
import requests
import json
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000/api/v1/api"

# You'll need to get a valid token first - login as HR or Admin
# For testing, you might need to update this token
AUTH_TOKEN = "YOUR_AUTH_TOKEN_HERE"

headers = {
    "Authorization": f"Bearer {AUTH_TOKEN}",
    "Content-Type": "application/json"
}

def test_attendance_report():
    """Test the attendance report endpoint"""
    
    # Test for August 2025 (month=7 in 0-indexed)
    params = {
        "month": 7,
        "year": 2025,
        "page": 1,
        "limit": 50
    }
    
    response = requests.get(
        f"{BASE_URL}/attendance/report",
        headers=headers,
        params=params
    )
    
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print("Report Structure:")
        print(f"- Success: {data.get('status')}")
        
        if 'data' in data:
            report_data = data['data']
            print(f"- Employees: {len(report_data.get('employees', []))}")
            print(f"- Period: {report_data.get('period', {})}")
            print(f"- Summary: {report_data.get('summary', {})}")
            print(f"- Pagination: {report_data.get('pagination', {})}")
            
            # Print first employee if exists
            if report_data.get('employees'):
                print("\nFirst Employee Sample:")
                print(json.dumps(report_data['employees'][0], indent=2))
        
        # Save full response for analysis
        with open('attendance_report_response.json', 'w') as f:
            json.dump(data, f, indent=2)
        print("\nFull response saved to attendance_report_response.json")
        
    else:
        print(f"Error: {response.text}")

def test_live_attendance():
    """Test the live attendance summary endpoint"""
    
    response = requests.get(
        f"{BASE_URL}/attendance/live-summary",
        headers=headers
    )
    
    print(f"\nLive Attendance Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print("Live Attendance Data:")
        print(json.dumps(data, indent=2))
    else:
        print(f"Error: {response.text}")

def test_departments():
    """Test the departments list endpoint"""
    
    response = requests.get(
        f"{BASE_URL}/attendance/departments",
        headers=headers
    )
    
    print(f"\nDepartments Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"Departments: {data}")
    else:
        print(f"Error: {response.text}")

if __name__ == "__main__":
    print("Testing Attendance Report API")
    print("=" * 50)
    
    # Uncomment and add your auth token to test
    # AUTH_TOKEN = "your_actual_token_here"
    
    # Test endpoints
    test_attendance_report()
    test_live_attendance()
    test_departments()
