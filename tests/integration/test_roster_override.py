#!/usr/bin/env python3
"""
Test script for roster override functionality.
This script tests the new /roster/validate-override and /roster/override-confirm endpoints.
"""

import asyncio
import json
import sys
from datetime import date, timedelta
from pathlib import Path

# Add the src directory to the path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import httpx
from src.core.config import settings


async def main():
    """Test roster override endpoints"""
    
    # Base URL for the API
    base_url = "http://localhost:8000"
    
    # Test data - a simple roster with a few employees
    test_roster_data = [
        {
            "SL_NO": 1,
            "CLIENT": "Apple",
            "EMP_ID": "IEIPL2416",
            "Location": "CHE",
            "Department": "Network Security",
            "Role": "L1",
            "NAME": "Test Employee 1",
            "day_1": "Morning",
            "day_2": "Morning",
            "day_3": "WO",
            "day_4": "Night",
            "day_5": "Night",
        },
        {
            "SL_NO": 2,
            "CLIENT": "Apple", 
            "EMP_ID": "IEIPL2417",
            "Location": "CHE",
            "Department": "Network Security",
            "Role": "L2",
            "NAME": "Test Employee 2",
            "day_1": "Afternoon",
            "day_2": "General", 
            "day_3": "WO",
            "day_4": "Morning",
            "day_5": "Morning",
        }
    ]
    
    # Calculate date range for testing (next 5 days from today)
    today = date.today()
    start_date = today + timedelta(days=1)
    end_date = start_date + timedelta(days=4)
    
    # Prepare validation request
    validation_request = {
        "roster_data": test_roster_data,
        "roster_start_date": start_date.isoformat(),
        "roster_end_date": end_date.isoformat(),
        "title": "Test Roster Override - Validation",
        "description": "Testing roster override validation endpoint"
    }
    
    print("🚀 Testing Roster Override Endpoints")
    print("="*50)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        
        # First, we need to get an authentication token
        print("\n1. Getting authentication token...")
        
        # Try to login with a test HR user (you may need to adjust credentials)
        login_data = {
            "email": "hr@example.com",  # Replace with actual HR user
            "password": "password123"   # Replace with actual password
        }
        
        try:
            auth_response = await client.post(f"{base_url}/api/v1/auth/login", json=login_data)
            if auth_response.status_code == 200:
                token = auth_response.json().get("access_token")
                headers = {"Authorization": f"Bearer {token}"}
                print("✅ Authentication successful")
            else:
                print("❌ Authentication failed. Using no auth for testing...")
                headers = {}
        except Exception as e:
            print(f"⚠️ Auth endpoint not available ({e}). Testing without auth...")
            headers = {}
        
        # Test 1: Test the validation endpoint
        print("\n2. Testing roster override validation endpoint...")
        
        try:
            validation_response = await client.post(
                f"{base_url}/api/v1/roster/validate-override",
                json=validation_request,
                headers=headers
            )
            
            print(f"Status Code: {validation_response.status_code}")
            
            if validation_response.status_code == 200:
                validation_result = validation_response.json()
                print("✅ Validation endpoint works!")
                print(f"   - Valid: {validation_result.get('is_valid')}")
                print(f"   - Has Changes: {validation_result.get('has_changes')}")
                print(f"   - Can Override: {validation_result.get('can_override')}")
                print(f"   - Total Employees: {validation_result.get('total_employees_new')}")
                print(f"   - Total Changes: {validation_result.get('total_changes')}")
                
                # Show change details if any
                if validation_result.get('modified_employees'):
                    print(f"   - Modified Employees: {len(validation_result['modified_employees'])}")
                if validation_result.get('added_employees'):
                    print(f"   - Added Employees: {len(validation_result['added_employees'])}")
                if validation_result.get('removed_employees'):
                    print(f"   - Removed Employees: {len(validation_result['removed_employees'])}")
                
                # Test 2: If validation successful, test confirmation endpoint
                if validation_result.get('can_override'):
                    print("\n3. Testing roster override confirmation endpoint...")
                    
                    confirmation_request = {
                        "validation_token": "test_token_123",  # Mock token
                        "roster_data": test_roster_data,
                        "title": "Test Roster Override - Confirmed",
                        "description": "Testing roster override confirmation endpoint",
                        "roster_start_date": start_date.isoformat(),
                        "roster_end_date": end_date.isoformat(),
                        "week_off_config": ["Saturday", "Sunday"],
                        "notify_employees": True,
                        "override_reason": "Testing roster override functionality",
                        "effective_immediately": True
                    }
                    
                    try:
                        confirm_response = await client.post(
                            f"{base_url}/api/v1/roster/override-confirm",
                            json=confirmation_request,
                            headers=headers
                        )
                        
                        print(f"Status Code: {confirm_response.status_code}")
                        
                        if confirm_response.status_code == 200:
                            confirm_result = confirm_response.json()
                            print("✅ Confirmation endpoint works!")
                            print(f"   - Success: {confirm_result.get('success')}")
                            print(f"   - Submission ID: {confirm_result.get('submission_id')}")
                            print(f"   - Employees Affected: {confirm_result.get('employees_affected')}")
                            print(f"   - Entries Processed: {confirm_result.get('total_entries_processed')}")
                            print(f"   - Notifications Sent: {confirm_result.get('notifications_sent')}")
                        else:
                            error_detail = confirm_response.json().get('detail', 'Unknown error')
                            print(f"❌ Confirmation failed: {error_detail}")
                    
                    except Exception as e:
                        print(f"❌ Error testing confirmation endpoint: {e}")
                else:
                    print("⚠️ Cannot test confirmation - validation indicates override not allowed")
                    
            else:
                error_detail = validation_response.json().get('detail', 'Unknown error')
                print(f"❌ Validation failed: {error_detail}")
                
        except Exception as e:
            print(f"❌ Error testing validation endpoint: {e}")
            
        # Test 3: Test basic roster endpoints for comparison
        print("\n4. Testing basic roster endpoints for comparison...")
        
        try:
            # Test validation schema endpoint
            schema_response = await client.get(
                f"{base_url}/api/v1/roster/validation-schema",
                headers=headers
            )
            
            if schema_response.status_code == 200:
                print("✅ Validation schema endpoint works")
            else:
                print("❌ Validation schema endpoint failed")
                
            # Test roster submissions list
            submissions_response = await client.get(
                f"{base_url}/api/v1/roster/submissions",
                headers=headers
            )
            
            if submissions_response.status_code == 200:
                submissions = submissions_response.json()
                print(f"✅ Submissions endpoint works - found {len(submissions.get('submissions', []))} submissions")
            else:
                print("❌ Submissions endpoint failed")
                
        except Exception as e:
            print(f"⚠️ Error testing basic endpoints: {e}")
    
    print("\n" + "="*50)
    print("🎯 Roster Override Testing Complete!")
    print("\nNext Steps:")
    print("1. Start the server: uv run uvicorn src.main:app --reload")
    print("2. Check the API docs: http://localhost:8000/docs")
    print("3. Test with actual HR credentials if authentication failed")
    print("4. Check database for existing roster entries to test real overrides")


if __name__ == "__main__":
    asyncio.run(main())