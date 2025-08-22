#!/usr/bin/env python3
"""Verify technical debt claims - comprehensive check"""

import os
import re
from pathlib import Path

def check_baseservice_usage():
    """Check how many services use BaseService"""
    services_dir = Path("src/services")
    total_services = 0
    using_baseservice = 0
    services_list = []
    
    for file in services_dir.glob("*.py"):
        if file.name in ["__init__.py", "base_service.py"]:
            continue
            
        total_services += 1
        content = file.read_text()
        
        # Check if class inherits from BaseService
        if re.search(r'class\s+\w+\(BaseService\[', content):
            using_baseservice += 1
            services_list.append(f"✅ {file.name}")
        else:
            services_list.append(f"❌ {file.name}")
    
    return total_services, using_baseservice, services_list

def check_validator_usage():
    """Check actual usage of validators (not just imports)"""
    services_dir = Path("src/services")
    api_dir = Path("src/api/v1/endpoints")
    
    total_files = 0
    files_using_validators = 0
    validator_calls = 0
    
    for directory in [services_dir, api_dir]:
        for file in directory.glob("*.py"):
            if file.name == "__init__.py":
                continue
                
            total_files += 1
            content = file.read_text()
            
            # Count actual validator method calls
            validate_calls = len(re.findall(r'validate\.\w+\(', content))
            if validate_calls > 0:
                files_using_validators += 1
                validator_calls += validate_calls
    
    return total_files, files_using_validators, validator_calls

def check_response_handler_usage():
    """Check response handler usage in API endpoints"""
    api_dir = Path("src/api/v1/endpoints")
    total_endpoints = 0
    using_handler = 0
    using_apiresponse = 0
    
    for file in api_dir.glob("*.py"):
        if file.name == "__init__.py":
            continue
            
        total_endpoints += 1
        content = file.read_text()
        
        if "@handle_db_transaction" in content or "@handle_service_errors" in content:
            using_handler += 1
        
        if "APIResponse." in content:
            using_apiresponse += 1
    
    return total_endpoints, using_handler, using_apiresponse

def check_test_coverage():
    """Check test file creation for services"""
    services_dir = Path("src/services")
    tests_dir = Path("tests/unit")
    
    services = []
    for file in services_dir.glob("*_service.py"):
        if file.name == "base_service.py":
            continue
        services.append(file.stem)
    
    tests_created = 0
    test_list = []
    
    for service in services:
        test_file = tests_dir / f"test_{service}.py"
        if test_file.exists():
            tests_created += 1
            test_list.append(f"✅ test_{service}.py")
        else:
            test_list.append(f"❌ test_{service}.py MISSING")
    
    return len(services), tests_created, test_list

# Run all checks
print("="*80)
print("TECHNICAL DEBT VERIFICATION REPORT")
print("="*80)

# BaseService Check
total_services, using_baseservice, services_list = check_baseservice_usage()
print(f"\n1. BaseService Adoption:")
print(f"   Services using BaseService: {using_baseservice}/{total_services} ({using_baseservice*100//total_services}%)")
print("   Details:")
for service in services_list[:10]:  # Show first 10
    print(f"      {service}")
if len(services_list) > 10:
    print(f"      ... and {len(services_list)-10} more")

# Validator Usage Check  
total_files, files_using, validator_calls = check_validator_usage()
print(f"\n2. Validator Usage:")
print(f"   Files using validators: {files_using}/{total_files} ({files_using*100//total_files}%)")
print(f"   Total validator calls found: {validator_calls}")

# Response Handler Check
total_endpoints, using_handler, using_apiresponse = check_response_handler_usage()
print(f"\n3. Response Handler Usage:")
print(f"   Endpoints using handlers: {using_handler}/{total_endpoints} ({using_handler*100//total_endpoints}%)")
print(f"   Endpoints using APIResponse: {using_apiresponse}/{total_endpoints} ({using_apiresponse*100//total_endpoints}%)")

# Test Coverage Check
total_services, tests_created, test_list = check_test_coverage()
print(f"\n4. Test Coverage:")
print(f"   Service tests created: {tests_created}/{total_services} ({tests_created*100//total_services}%)")
print("   Details:")
for test in test_list[:10]:  # Show first 10
    print(f"      {test}")
if len(test_list) > 10:
    print(f"      ... and {len(test_list)-10} more")

print("\n" + "="*80)
print("SUMMARY:")
print("="*80)

# Calculate overall completion
overall = (
    (using_baseservice*100//total_services) +
    (files_using*100//total_files) + 
    (using_handler*100//total_endpoints) +
    (tests_created*100//total_services)
) / 4

print(f"Overall Technical Debt Reduction: {overall:.1f}%")

if overall < 50:
    print("❌ CRITICAL: Less than 50% complete - significant work remains")
elif overall < 80:
    print("⚠️ WARNING: Partial implementation - more work needed")
else:
    print("✅ GOOD: Most technical debt has been addressed")
