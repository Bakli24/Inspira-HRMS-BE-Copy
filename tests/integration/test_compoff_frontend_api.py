#!/usr/bin/env python3
"""
Test the comp-off API endpoints that the frontend calls
"""

import asyncio
import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:8001"
LOGIN_URL = f"{BASE_URL}/api/v1/auth/login"

# Credentials provided by user
USERNAME = "sudipta.samal@inspiraenterprise.com"
PASSWORD = "Sudi@3948"

def get_auth_token():
    """Get JWT token for API authentication"""
    print("🔐 Getting authentication token...")
    
    login_data = {
        "work_email": USERNAME,
        "password": PASSWORD
    }
    
    try:
        response = requests.post(LOGIN_URL, json=login_data)
        response.raise_for_status()
        
        data = response.json()
        token = data.get("access_token")
        
        if not token:
            print("❌ No access token in response")
            return None
            
        print("✅ Authentication successful!")
        return token
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Authentication failed: {e}")
        return None

def test_api_endpoint(endpoint, token, method="GET", data=None):
    """Test a specific API endpoint"""
    url = f"{BASE_URL}{endpoint}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data)
        else:
            raise ValueError(f"Unsupported method: {method}")
            
        response.raise_for_status()
        return response.json()
        
    except requests.exceptions.RequestException as e:
        print(f"❌ API call failed for {endpoint}: {e}")
        if hasattr(e, 'response') and e.response:
            try:
                error_data = e.response.json()
                print(f"   Error details: {error_data}")
            except:
                print(f"   Response text: {e.response.text[:200]}")
        return None

def main():
    print("🧪 Testing Comp-Off Frontend API Integration")
    print("=" * 50)
    
    # Get authentication token
    token = get_auth_token()
    if not token:
        print("❌ Cannot proceed without authentication")
        return False
    
    # Test endpoints that the frontend calls
    endpoints_to_test = [
        {
            "name": "Balance Summary",
            "endpoint": "/api/v1/compoff/balance/summary",
            "method": "GET"
        },
        {
            "name": "Balance Details", 
            "endpoint": "/api/v1/compoff/balance?include_expired=false&include_used=false",
            "method": "GET"
        },
        {
            "name": "Credit Requests",
            "endpoint": "/api/v1/compoff/credit/requests",
            "method": "GET"
        },
        {
            "name": "Avail Requests",
            "endpoint": "/api/v1/compoff/avail/requests", 
            "method": "GET"
        }
    ]
    
    results = {}
    
    for test_case in endpoints_to_test:
        print(f"\n🧪 Testing {test_case['name']}...")
        print(f"   Endpoint: {test_case['endpoint']}")
        
        result = test_api_endpoint(
            test_case['endpoint'], 
            token, 
            test_case['method'], 
            test_case.get('data')
        )
        
        if result is not None:
            print(f"   ✅ Success! Response type: {type(result)}")
            if isinstance(result, dict):
                print(f"   📋 Keys: {list(result.keys())}")
            elif isinstance(result, list):
                print(f"   📋 Array length: {len(result)}")
                if len(result) > 0:
                    print(f"   📋 First item keys: {list(result[0].keys()) if isinstance(result[0], dict) else 'Not dict'}")
            results[test_case['name']] = result
        else:
            print(f"   ❌ Failed")
            results[test_case['name']] = None
    
    # Print summary
    print(f"\n🎯 Test Summary")
    print("=" * 50)
    
    successful_tests = sum(1 for result in results.values() if result is not None)
    total_tests = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result is not None else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\n📊 Results: {successful_tests}/{total_tests} tests passed")
    
    # Show sample data if available
    if results.get("Balance Summary"):
        summary = results["Balance Summary"]
        print(f"\n💰 Balance Summary Sample:")
        print(f"   Available Credits: {summary.get('total_credits_available', 0)}")
        print(f"   Total Earned: {summary.get('total_credits_earned', 0)}")
        print(f"   Pending Requests: {summary.get('pending_credit_requests', 0)}")
    
    if results.get("Balance Details"):
        balances = results["Balance Details"]
        print(f"\n📋 Balance Details Sample:")
        print(f"   Balance Records: {len(balances) if isinstance(balances, list) else 'Not array'}")
        if isinstance(balances, list) and len(balances) > 0:
            sample = balances[0]
            print(f"   Sample record: work_date={sample.get('work_date')}, credits_available={sample.get('credits_available')}")
    
    if successful_tests == total_tests:
        print(f"\n🎉 ALL TESTS PASSED!")
        print(f"✅ Frontend comp-off API integration is working correctly!")
        print(f"✅ User should now see comp-off balance details in the UI")
        return True
    else:
        print(f"\n⚠️  Some tests failed. Check the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)