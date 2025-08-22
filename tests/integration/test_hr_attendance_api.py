#!/usr/bin/env python3
"""
Test script for HR attendance report API
Authenticates as HR user and tests the attendance report
"""

import requests
import json

def test_hr_attendance_report():
    """Test the HR attendance report API with proper authentication"""
    
    base_url = "http://127.0.0.1:8000/api/v1"
    
    # Step 1: Authenticate as HR user
    print("🔐 Authenticating as HR user...")
    
    login_data = {
        "work_email": "rashmi.deshpande@inspiraenterprise.com",
        "password": "Sudi@3948"
    }
    
    try:
        login_response = requests.post(
            f"{base_url}/auth/login",
            json=login_data,
            headers={"Content-Type": "application/json"}
        )
        
        if login_response.status_code != 200:
            print(f"❌ Login failed: {login_response.status_code}")
            print(f"Response: {login_response.text}")
            return False
            
        login_result = login_response.json()
        access_token = login_result.get("access_token")
        
        if not access_token:
            print("❌ No access token received")
            return False
            
        print("✅ Authentication successful!")
        
        # Step 2: Test the attendance report API
        print("\n📊 Testing HR attendance report API...")
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        # Test parameters - August 2025 (month=7 since it's 0-indexed)
        params = {
            "month": 7,  # August (0-indexed, so 7 = August)
            "year": 2025,
            "page": 1,
            "limit": 50,
            "search": "IEIPL2708"
        }
        
        print(f"Parameters: {params}")
        
        report_response = requests.get(
            f"{base_url}/attendance/report",
            params=params,
            headers=headers
        )
        
        print(f"Status Code: {report_response.status_code}")
        
        if report_response.status_code == 200:
            result = report_response.json()
            print("✅ API call successful!")
            print("\n📋 Response summary:")
            
            if result.get("success"):
                data = result.get("data", {})
                employees = data.get("employees", [])
                summary = data.get("summary", {})
                period = data.get("period", {})
                
                print(f"  📅 Period: {period}")
                print(f"  👥 Employees found: {len(employees)}")
                print(f"  📊 Summary: {summary}")
                
                if employees:
                    print("\n👤 Employee details:")
                    for emp in employees:
                        print(f"  - {emp.get('empCode', 'N/A')}: {emp.get('empName', 'N/A')}")
                        print(f"    Present Days: {emp.get('totalPresentDays', 0)}")
                        print(f"    Payable Days: {emp.get('totalPayableDays', 0)}")
                        print(f"    Attendance Data: {emp.get('attendance_data', {})}")
                        
                else:
                    print("  ⚠️ No employees found matching search criteria")
                    
            else:
                print(f"  ❌ API returned error: {result}")
                
        else:
            print(f"❌ API call failed: {report_response.status_code}")
            print(f"Response: {report_response.text}")
            return False
            
        return True
        
    except Exception as e:
        print(f"💥 Error: {e}")
        return False

if __name__ == "__main__":
    print("🧪 HR Attendance Report API Test")
    print("=" * 50)
    
    success = test_hr_attendance_report()
    
    if success:
        print("\n✅ Test completed successfully!")
        print("💡 The HR attendance report API is working correctly")
        print("🔗 URL: http://127.0.0.1:8000/api/v1/attendance/report?month=7&year=2025&search=IEIPL2708")
    else:
        print("\n❌ Test failed!")
        print("💡 Check the authentication credentials and API endpoint")