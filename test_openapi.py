"""Quick test to verify OpenAPI schema generation works"""
import sys
sys.path.insert(0, 'c:/Coding/ATS-New/Inspira-HRMS-BE')

try:
    from src.main import app
    
    # Try to access the openapi schema
    schema = app.openapi()
    print("✅ SUCCESS: OpenAPI schema generated successfully!")
    print(f"   Title: {schema.get('info', {}).get('title')}")
    print(f"   Version: {schema.get('info', {}).get('version')}")
    print(f"   Paths count: {len(schema.get('paths', {}))}")
except Exception as e:
    print(f"❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
