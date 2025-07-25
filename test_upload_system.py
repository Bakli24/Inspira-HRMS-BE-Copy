"""
Test script to demonstrate the Excel upload system functionality
"""

import asyncio
import json
from pathlib import Path
from src.utils.file_upload import file_upload_service
from src.core.config import get_settings

async def test_upload_system():
    """Test the file upload system"""
    
    settings = get_settings()
    
    print("🧪 Testing Excel Upload System")
    print("=" * 50)
    
    # Test 1: Configuration
    print("1️⃣ Configuration Test:")
    print(f"   Media Root: {settings.media_root}")
    print(f"   Max File Size: {settings.max_file_size_mb}MB")
    print(f"   Allowed Extensions: {settings.allowed_file_extensions}")
    print(f"   Max File Size Bytes: {settings.max_file_size_bytes:,}")
    
    # Check directories
    media_path = Path(settings.media_root)
    print(f"\n📁 Directory Status:")
    print(f"   Media root exists: {media_path.exists()}")
    print(f"   Uploads dir exists: {(media_path / 'uploads').exists()}")
    print(f"   Shifts dir exists: {(media_path / 'shifts').exists()}")
    print(f"   Temp dir exists: {(media_path / 'temp').exists()}")
    
    # Test 2: File Info (if test Excel exists)
    test_file = Path("/home/osboxes/workspace/hrms-portal/Inspira-HRMS-BE/shift-masked.xlsx")
    if test_file.exists():
        print(f"\n2️⃣ Test File Analysis:")
        print(f"   File: {test_file.name}")
        print(f"   Size: {test_file.stat().st_size / (1024*1024):.2f} MB")
        print(f"   Extension: {test_file.suffix}")
        
        # Test file validation (without actual upload)
        print(f"\n3️⃣ File Validation Test:")
        try:
            # Create a mock UploadFile-like object for testing
            class MockUploadFile:
                def __init__(self, filename, size):
                    self.filename = filename
                    self.size = size
            
            mock_file = MockUploadFile(test_file.name, test_file.stat().st_size)
            validation_result = file_upload_service.validate_file(mock_file)
            
            print(f"   ✅ Validation passed!")
            print(f"   Filename: {validation_result['filename']}")
            print(f"   Extension: {validation_result['extension']}")
            print(f"   MIME Type: {validation_result['mime_type']}")
            print(f"   Size: {validation_result['size']} bytes")
            
        except Exception as e:
            print(f"   ❌ Validation failed: {e}")
    
    # Test 3: Filename generation
    print(f"\n4️⃣ Filename Generation Test:")
    secure_filename = file_upload_service.generate_secure_filename("employee_shifts.xlsx", "shifts")
    print(f"   Original: employee_shifts.xlsx")
    print(f"   Secure: {secure_filename}")
    
    # Test with special characters
    special_filename = file_upload_service.generate_secure_filename("Employee Shifts (May 2025) - Final!.xlsx", "uploads")
    print(f"   Original: Employee Shifts (May 2025) - Final!.xlsx")
    print(f"   Secure: {special_filename}")
    
    print(f"\n✅ Upload System Test Complete!")
    print(f"\n📚 Usage Instructions:")
    print(f"   1. Start the development server: uv run uvicorn src.main:app --reload")
    print(f"   2. Get JWT token: POST /generate-jwt with admin credentials")
    print(f"   3. Upload file: POST /api/v1/dev/upload-excel with Bearer token")
    print(f"   4. List files: GET /api/v1/dev/uploads")
    print(f"   5. File details: GET /api/v1/dev/uploads/{{file_id}}")
    
    print(f"\n🔧 API Endpoints Available:")
    print(f"   - POST /api/v1/dev/upload-excel     (Upload Excel file)")
    print(f"   - GET  /api/v1/dev/uploads          (List uploaded files)")
    print(f"   - GET  /api/v1/dev/uploads/{{id}}     (Get file details)")
    print(f"   - DEL  /api/v1/dev/uploads/{{id}}     (Delete file)")
    print(f"   - GET  /api/v1/dev/system-info      (System information)")

if __name__ == "__main__":
    asyncio.run(test_upload_system())