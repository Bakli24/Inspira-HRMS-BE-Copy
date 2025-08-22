import requests
import json

# Test the attendance API with authentication
def test_attendance_api():
    base_url = "http://127.0.0.1:8000"
    
    # Login first
    login_data = {
        "work_email": "rashmi.deshpande@inspiraenterprise.com",
        "password": "OneI@2416"
    }
    
    try:
        # Login
        login_response = requests.post(f"{base_url}/api/v1/auth/login", json=login_data)
        
        if login_response.status_code == 200:
            login_json = login_response.json()
            print(f"Login response: {login_json}")
            
            if "access_token" in login_json:
                token = login_json["access_token"]
                print("Login successful!")
            else:
                print(f"No access_token found in response: {login_json}")
                return
            
            # Make attendance API request
            headers = {"Authorization": f"Bearer {token}"}
            
            response = requests.get(
                f"{base_url}/api/v1/api/attendance/report?month=7&year=2025&page=1&limit=50&search=IEIPL2708",
                headers=headers
            )
            
            if response.status_code == 200:
                data = response.json()["data"]
                
                if data["employees"]:
                    emp = data["employees"][0]
                    print(f"\nEmployee: {emp['empName']} ({emp['empCode']})")
                    print(f"Total Payable Days: {emp['totalPayableDays']}")
                    print(f"Total Present Days: {emp['totalPresentDays']}")
                    print(f"Total Absent Days: {emp['totalAbsentDays']}")
                    
                    print(f"\nAttendance Data:")
                    attendance = emp["attendance_data"]
                    
                    # Check specific dates we're interested in
                    key_dates = {
                        "12": "12th Aug (should be P - 9 hours worked)",
                        "17": "17th Aug (should be 0.5P - 6 hours on WO)",  
                        "20": "20th Aug (should be CO - approved comp off)"
                    }
                    
                    for day, description in key_dates.items():
                        if day in attendance:
                            print(f"  {description}: {attendance[day]}")
                    
                    # Show period info
                    period = data["period"]
                    print(f"\nPeriod: {period['start_date']} to {period['end_date']}")
                    
                else:
                    print("No employees found")
            else:
                print(f"API Error: {response.status_code} - {response.text}")
        else:
            print(f"Login failed: {login_response.status_code} - {login_response.text}")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_attendance_api()