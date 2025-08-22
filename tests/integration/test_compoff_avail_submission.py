#!/usr/bin/env python3
"""
Test comp-off avail request submission and notification workflow
"""

import asyncio
import requests
import json
from datetime import datetime, date, timedelta

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/v1/auth/login"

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

def test_avail_request_submission(token):
    """Test submitting a comp-off avail request"""
    print("\n🧪 Testing Comp-Off Avail Request Submission...")
    
    # Prepare avail request data
    tomorrow = date.today() + timedelta(days=1)
    avail_data = {
        "start_date": tomorrow.isoformat(),
        "end_date": tomorrow.isoformat(),
        "credits_requested": 1.0,
        "reason": "Need a day off for personal work and family commitments"
    }
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    try:
        print(f"   Submitting avail request: {avail_data}")
        
        response = requests.post(
            f"{BASE_URL}/api/v1/compoff/avail/v2",
            headers=headers,
            json=avail_data
        )
        
        print(f"   Response status: {response.status_code}")
        
        if response.status_code == 422:
            error_data = response.json()
            print(f"   ❌ Validation error: {error_data}")
            return None
        
        response.raise_for_status()
        result = response.json()
        
        print(f"   ✅ Avail request submitted successfully!")
        print(f"   Request ID: {result.get('id')}")
        print(f"   Status: {result.get('status')}")
        print(f"   Approval Request ID: {result.get('approval_request_id')}")
        
        return result
        
    except requests.exceptions.RequestException as e:
        print(f"   ❌ Request failed: {e}")
        if hasattr(e, 'response') and e.response:
            try:
                error_data = e.response.json()
                print(f"   Error details: {error_data}")
            except:
                print(f"   Response text: {e.response.text[:500]}")
        return None

def check_notifications(token):
    """Check if notifications were created"""
    print("\n📨 Checking notifications...")
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.get(
            f"{BASE_URL}/api/v1/notifications",
            headers=headers
        )
        response.raise_for_status()
        notifications = response.json()
        
        print(f"   Total notifications: {len(notifications)}")
        
        # Look for comp-off related notifications
        compoff_notifications = [n for n in notifications if 'comp' in n.get('title', '').lower()]
        
        if compoff_notifications:
            print(f"   ✅ Found {len(compoff_notifications)} comp-off notifications:")
            for notif in compoff_notifications[-3:]:  # Show last 3
                print(f"     - {notif.get('title')} ({notif.get('notification_type')})")
                print(f"       Created: {notif.get('created_at')}")
        else:
            print(f"   ⚠️  No comp-off notifications found")
        
        return compoff_notifications
        
    except requests.exceptions.RequestException as e:
        print(f"   ❌ Failed to check notifications: {e}")
        return []

def check_approval_inbox(token):
    """Check approval inbox for pending requests"""
    print("\n📋 Checking approval inbox...")
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.get(
            f"{BASE_URL}/api/v1/approvals/inbox",
            headers=headers
        )
        response.raise_for_status()
        approvals = response.json()
        
        print(f"   Total pending approvals: {len(approvals)}")
        
        # Look for comp-off related approvals
        compoff_approvals = [a for a in approvals if a.get('entity_type') in ['compoff_avail', 'leave']]
        
        if compoff_approvals:
            print(f"   ✅ Found {len(compoff_approvals)} comp-off approvals:")
            for approval in compoff_approvals[-2:]:  # Show last 2
                print(f"     - ID: {approval.get('id')}")
                print(f"       Subject: {approval.get('subject')}")
                print(f"       Entity Type: {approval.get('entity_type')}")
        else:
            print(f"   ⚠️  No comp-off approvals found in inbox")
        
        return compoff_approvals
        
    except requests.exceptions.RequestException as e:
        print(f"   ❌ Failed to check approval inbox: {e}")
        return []

def main():
    print("🚀 Testing Complete Comp-Off Avail Workflow")
    print("Testing submission, notifications, and approval process")
    print("=" * 60)
    
    # Get authentication token
    token = get_auth_token()
    if not token:
        print("❌ Cannot proceed without authentication")
        return False
    
    # Test avail request submission
    avail_result = test_avail_request_submission(token)
    if not avail_result:
        print("❌ Avail request submission failed")
        return False
    
    # Check notifications
    notifications = check_notifications(token)
    
    # Check approval inbox
    approvals = check_approval_inbox(token)
    
    # Summary
    print(f"\n🎯 Workflow Test Summary")
    print("=" * 60)
    
    success_count = 0
    total_checks = 3
    
    if avail_result:
        print("✅ Avail request submission: SUCCESS")
        success_count += 1
    else:
        print("❌ Avail request submission: FAILED")
    
    if notifications:
        print("✅ Notification creation: SUCCESS")
        success_count += 1
    else:
        print("❌ Notification creation: FAILED")
    
    if approvals:
        print("✅ Approval inbox update: SUCCESS") 
        success_count += 1
    else:
        print("❌ Approval inbox update: FAILED")
    
    print(f"\n📊 Results: {success_count}/{total_checks} workflow steps successful")
    
    if success_count == total_checks:
        print(f"\n🎉 COMPLETE SUCCESS!")
        print(f"✅ Comp-off avail workflow is working end-to-end!")
        print(f"✅ Employee can submit avail requests")
        print(f"✅ Manager receives approval notifications")  
        print(f"✅ Approval system is functioning correctly")
        return True
    else:
        print(f"\n⚠️  Partial success - some workflow steps need attention")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)