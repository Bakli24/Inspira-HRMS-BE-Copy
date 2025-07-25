# Developer Excel Upload Utility

## Overview

This utility provides a secure, production-ready system for uploading Excel files with comprehensive sanitization, validation, and audit tracking. It's designed specifically for developer tools and testing purposes within the Inspira HRMS system.

## Features

### 🔒 Security Features
- **File Sanitization**: Removes unsafe characters from filenames
- **Content Validation**: Verifies Excel file integrity using openpyxl and pandas
- **Size Limits**: Configurable file size restrictions (default: 10MB)
- **Extension Filtering**: Only allows `.xlsx`, `.xls`, and `.csv` files
- **Path Safety**: Prevents directory traversal attacks

### 📁 File Management
- **Industry Standard Naming**: `{category}_{timestamp}_{uuid}_{hash}_{sanitized_name}.xlsx`
- **Content Hashing**: SHA-256 hash for file integrity verification
- **Organized Storage**: Separate directories for different file categories
- **Duplicate Detection**: Hash-based duplicate file detection

### 📊 Audit & Tracking
- **Database Logging**: Complete audit trail of all uploads
- **User Tracking**: Records who uploaded each file
- **Processing Status**: Tracks file processing stages
- **Metadata Storage**: Flexible JSON metadata field

## Configuration

### Environment Variables

```bash
# File Storage Configuration
MEDIA_ROOT=/path/to/media/directory
MAX_FILE_SIZE_MB=10
ALLOWED_FILE_EXTENSIONS=.xlsx,.xls,.csv
```

### Directory Structure
```
media/
├── uploads/    # General file uploads
├── shifts/     # Shift schedule files
└── temp/       # Temporary files
```

## API Endpoints

### Authentication
All endpoints require JWT authentication. Obtain a token using:

```bash
POST /generate-jwt
Content-Type: application/x-www-form-urlencoded

email=admin@inspira.com&password=admin123&expires_in_hours=24
```

### 1. Upload Excel File

**Endpoint**: `POST /api/v1/dev/upload-excel`

**Headers**:
```
Authorization: Bearer <jwt_token>
Content-Type: multipart/form-data
```

**Parameters**:
- `file` (required): Excel file to upload
- `category` (optional): File category (`uploads`, `shifts`) - default: `uploads`
- `description` (optional): Description for audit purposes

**Example**:
```bash
curl -X POST "http://localhost:8000/api/v1/dev/upload-excel" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -F "file=@shift-masked.xlsx" \
  -F "category=shifts" \
  -F "description=May 2025 shift schedule"
```

**Response**:
```json
{
  "success": true,
  "message": "File uploaded successfully",
  "file": {
    "database_id": "550e8400-e29b-41d4-a716-446655440000",
    "original_filename": "shift-masked.xlsx",
    "stored_filename": "shifts_20250724_14h30m45s_a1b2c3d4_abc123_shift-masked.xlsx",
    "file_path": "/media/shifts/shifts_20250724_14h30m45s_a1b2c3d4_abc123_shift-masked.xlsx",
    "relative_path": "shifts/shifts_20250724_14h30m45s_a1b2c3d4_abc123_shift-masked.xlsx",
    "category": "shifts",
    "size_bytes": 14174,
    "size_mb": 0.01,
    "file_hash": "abc123def456",
    "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "extension": ".xlsx",
    "uploaded_at": "2025-07-24T14:30:45.123456",
    "uploaded_by": {
      "id": "admin-uuid",
      "name": "Super Administrator",
      "employee_id": "ADMIN001"
    },
    "is_valid": true
  },
  "audit": {
    "tracked_in_database": true,
    "secure_storage": true,
    "filename_sanitized": true,
    "content_validated": true
  }
}
```

### 2. List Uploaded Files

**Endpoint**: `GET /api/v1/dev/uploads`

**Parameters**:
- `category` (optional): Filter by category
- `limit` (optional): Number of files to return (default: 50)
- `offset` (optional): Pagination offset (default: 0)

**Example**:
```bash
curl -X GET "http://localhost:8000/api/v1/dev/uploads?category=shifts&limit=10" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

### 3. Get File Details

**Endpoint**: `GET /api/v1/dev/uploads/{file_id}`

**Example**:
```bash
curl -X GET "http://localhost:8000/api/v1/dev/uploads/550e8400-e29b-41d4-a716-446655440000" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

### 4. Delete File

**Endpoint**: `DELETE /api/v1/dev/uploads/{file_id}`

**Parameters**:
- `reason` (optional): Reason for deletion

**Example**:
```bash
curl -X DELETE "http://localhost:8000/api/v1/dev/uploads/550e8400-e29b-41d4-a716-446655440000" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -F "reason=Test file no longer needed"
```

### 5. System Information

**Endpoint**: `GET /api/v1/dev/system-info`

**Example**:
```bash
curl -X GET "http://localhost:8000/api/v1/dev/system-info" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

## File Naming Convention

The system generates secure filenames using this pattern:
```
{category}_{timestamp}_{uuid}_{hash}_{sanitized_name}.{ext}
```

**Example**:
```
shifts_20250724_14h30m45s_a1b2c3d4_abc123_employee_shifts.xlsx
```

**Components**:
- `shifts`: File category
- `20250724_14h30m45s`: Timestamp (YYYYMMDD_HHhMMmSSs)
- `a1b2c3d4`: Unique identifier (first 8 chars of UUID)
- `abc123`: Content hash (first 12 chars of SHA-256)
- `employee_shifts`: Sanitized original filename
- `.xlsx`: File extension

## Database Schema

### uploaded_files Table
```sql
CREATE TABLE uploaded_files (
    id UUID PRIMARY KEY,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) UNIQUE NOT NULL,
    file_hash VARCHAR(64) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    relative_path VARCHAR(500) NOT NULL,
    category VARCHAR(50) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_extension VARCHAR(10) NOT NULL,
    size_bytes INTEGER NOT NULL,
    size_mb FLOAT NOT NULL,
    uploaded_by UUID REFERENCES employees(id),
    uploaded_at TIMESTAMP DEFAULT NOW(),
    is_valid BOOLEAN DEFAULT TRUE,
    is_processed BOOLEAN DEFAULT FALSE,
    processing_status VARCHAR(50),
    processing_error TEXT,
    processed_at TIMESTAMP,
    processed_by UUID REFERENCES employees(id),
    is_active BOOLEAN DEFAULT TRUE,
    deleted_at TIMESTAMP,
    deleted_by UUID REFERENCES employees(id),
    deletion_reason TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    metadata TEXT -- JSON string
);
```

### shift_schedule_uploads Table
```sql
CREATE TABLE shift_schedule_uploads (
    id UUID PRIMARY KEY,
    file_id UUID NOT NULL REFERENCES uploaded_files(id),
    schedule_month INTEGER,
    schedule_year INTEGER,
    schedule_period VARCHAR(50),
    total_employees INTEGER,
    total_assignments INTEGER,
    successful_assignments INTEGER,
    failed_assignments INTEGER,
    validation_errors TEXT,
    validation_warnings TEXT,
    import_status VARCHAR(50) DEFAULT 'pending',
    import_started_at TIMESTAMP,
    import_completed_at TIMESTAMP,
    import_error TEXT,
    uploaded_by UUID NOT NULL REFERENCES employees(id),
    processed_by UUID REFERENCES employees(id),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

## Error Handling

### Common Error Responses

#### File Too Large
```json
{
  "detail": "File size (15.2MB) exceeds maximum allowed size (10MB)"
}
```

#### Invalid File Type
```json
{
  "detail": "File type '.pdf' not allowed. Allowed types: .xlsx, .xls, .csv"
}
```

#### Invalid Excel File
```json
{
  "detail": "Invalid Excel file: Unable to read file format"
}
```

#### Authentication Required
```json
{
  "detail": "Not authenticated"
}
```

## Usage Examples

### Python Script Example
```python
import requests
import json

# Get JWT token
token_response = requests.post(
    "http://localhost:8000/generate-jwt",
    data={
        "email": "admin@inspira.com",
        "password": "admin123",
        "expires_in_hours": 24
    }
)
token = token_response.json()["token"]

# Upload file
with open("shift-masked.xlsx", "rb") as f:
    upload_response = requests.post(
        "http://localhost:8000/api/v1/dev/upload-excel",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": f},
        data={
            "category": "shifts",
            "description": "May 2025 shift schedule"
        }
    )

print(json.dumps(upload_response.json(), indent=2))
```

### JavaScript/Node.js Example
```javascript
const FormData = require('form-data');
const fs = require('fs');
const axios = require('axios');

async function uploadFile() {
    // Get JWT token
    const tokenResponse = await axios.post('http://localhost:8000/generate-jwt', 
        'email=admin@inspira.com&password=admin123&expires_in_hours=24',
        { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } }
    );
    
    const token = tokenResponse.data.token;
    
    // Upload file
    const form = new FormData();
    form.append('file', fs.createReadStream('shift-masked.xlsx'));
    form.append('category', 'shifts');
    form.append('description', 'May 2025 shift schedule');
    
    const uploadResponse = await axios.post(
        'http://localhost:8000/api/v1/dev/upload-excel',
        form,
        {
            headers: {
                ...form.getHeaders(),
                'Authorization': `Bearer ${token}`
            }
        }
    );
    
    console.log(JSON.stringify(uploadResponse.data, null, 2));
}

uploadFile();
```

## Testing

Run the test script to verify system functionality:
```bash
uv run python test_upload_system.py
```

This will test:
- Configuration settings
- Directory structure
- File validation
- Filename sanitization
- Security measures

## Security Considerations

1. **Authentication**: All endpoints require valid JWT tokens
2. **File Validation**: Content-based validation prevents malicious files
3. **Path Safety**: Prevents directory traversal attacks
4. **Size Limits**: Prevents DoS attacks via large files
5. **Content Hashing**: Enables integrity verification
6. **Audit Trail**: Complete logging for security investigations

## Performance Features

1. **Async Processing**: Non-blocking file operations
2. **Stream Processing**: Memory-efficient file handling
3. **Database Indexing**: Optimized queries for file lookups
4. **Content Caching**: Hash-based duplicate detection

## Future Enhancements

- [ ] Virus scanning integration
- [ ] Automatic file compression
- [ ] Batch upload support
- [ ] File preview generation
- [ ] Integration with cloud storage (S3, Azure Blob)
- [ ] Advanced RBAC for file access
- [ ] File versioning system
- [ ] Automatic cleanup of old files

## Support

For issues or questions:
1. Check the logs in the `logs/` directory
2. Verify environment configuration
3. Test with the provided test script
4. Review the API documentation at `/docs` (development mode)

---

**Note**: This utility is designed for development and testing purposes. Ensure proper security measures are in place before using in production environments.