"""
File upload utilities for secure file handling and storage.
Provides sanitization, validation, and industry-standard naming conventions.
"""

import hashlib
import mimetypes
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4
# File header signatures for validation
FILE_SIGNATURES = {
    b'\x50\x4B\x03\x04': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',  # XLSX
    b'\x50\x4B\x05\x06': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',  # XLSX empty
    b'\xD0\xCF\x11\xE0': 'application/vnd.ms-excel',  # XLS
    b'\x25\x50\x44\x46': 'application/pdf',  # PDF
    b'\x89\x50\x4E\x47': 'image/png',  # PNG
    b'\xFF\xD8\xFF': 'image/jpeg',  # JPEG
    b'\x47\x49\x46\x38': 'image/gif',  # GIF
}
import io

import pandas as pd
from fastapi import HTTPException, UploadFile
from openpyxl import load_workbook
import defusedxml.ElementTree as ET
from defusedxml import defuse_stdlib
import zipfile
import xml.etree.ElementTree as XMLElementTree

# Defuse XML processing globally to prevent XXE attacks
defuse_stdlib()

from src.core.config import get_settings


class FileUploadService:
    """Service for handling secure file uploads with validation and sanitization"""

    def __init__(self):
        self.settings = get_settings()
        self.media_root = Path(self.settings.media_root)
        
        # Allowed MIME types mapping to extensions for security
        self.allowed_mime_types = {
            '.xlsx': ['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
            '.xls': ['application/vnd.ms-excel'],
            '.csv': ['text/csv', 'application/csv', 'text/plain'],
            '.pdf': ['application/pdf'],
            '.txt': ['text/plain'],
            '.json': ['application/json', 'text/json'],
            '.png': ['image/png'],
            '.jpg': ['image/jpeg'],
            '.jpeg': ['image/jpeg'],
            '.gif': ['image/gif']
        }

    async def validate_file(self, file: UploadFile) -> dict[str, Any]:
        """
        Validate uploaded file for security and format compliance with MIME type verification

        Args:
            file: FastAPI UploadFile object

        Returns:
            Dict containing file metadata and validation results

        Raises:
            HTTPException: If file validation fails
        """

        # Check file size
        if hasattr(file, "size") and file.size:
            if file.size > self.settings.max_file_size_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"File size ({file.size / (1024*1024):.1f}MB) exceeds maximum allowed size ({self.settings.max_file_size_mb}MB)",
                )

        # Check file extension
        file_extension = Path(file.filename).suffix.lower()
        if file_extension not in self.settings.allowed_file_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"File type '{file_extension}' not allowed. Allowed types: {', '.join(self.settings.allowed_file_extensions)}",
            )

        # Validate filename
        if not self._is_safe_filename(file.filename):
            raise HTTPException(
                status_code=400,
                detail="Invalid filename. Use only alphanumeric characters, hyphens, underscores, and dots.",
            )

        # Read file content for MIME validation
        file_content = await file.read()
        await file.seek(0)  # Reset file pointer

        # Validate file is not empty
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="File is empty")

        # Check actual MIME type using file content (file headers)
        actual_mime = self._detect_mime_from_content(file_content)
        if not actual_mime:
            # Fallback to filename-based detection
            actual_mime = mimetypes.guess_type(file.filename)[0]

        # Verify MIME type matches extension
        if file_extension in self.allowed_mime_types:
            allowed_mimes = self.allowed_mime_types[file_extension]
            if actual_mime not in allowed_mimes:
                raise HTTPException(
                    status_code=400,
                    detail=f"File content doesn't match extension. Expected MIME types: {allowed_mimes}, got: {actual_mime}",
                )

        # Additional security checks for specific file types
        await self._perform_content_security_checks(file_content, file_extension, file.filename)

        return {
            "filename": file.filename,
            "extension": file_extension,
            "mime_type": actual_mime,
            "size": len(file_content),
        }

    def generate_secure_filename(
        self, original_filename: str, category: str = "uploads"
    ) -> str:
        """
        Generate industry-standard filename for audit and tracking

        Format: {category}_{timestamp}_{uuid}_{hash}_{sanitized_name}
        Example: shifts_20250723_14h30m45s_a1b2c3d4_abc123_employee_shifts.xlsx

        Args:
            original_filename: Original file name
            category: File category (shifts, uploads, etc.)

        Returns:
            Secure filename with industry standard naming convention
        """

        # Extract extension
        file_path = Path(original_filename)
        extension = file_path.suffix.lower()
        name_without_ext = file_path.stem

        # Sanitize original name
        sanitized_name = self._sanitize_filename(name_without_ext)

        # Generate timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%Hh%Mm%Ss")

        # Generate UUID (first 8 chars for brevity)
        file_uuid = str(uuid4())[:8]

        # Generate content hash placeholder (will be updated after file write)
        content_hash = "pending"

        # Construct filename
        secure_filename = f"{category}_{timestamp}_{file_uuid}_{content_hash}_{sanitized_name}{extension}"

        return secure_filename

    def calculate_file_hash(self, file_path: Path) -> str:
        """Calculate SHA-256 hash of file content for integrity verification"""
        hash_sha256 = hashlib.sha256()

        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)

        return hash_sha256.hexdigest()[:12]  # First 12 chars for filename

    async def save_file(
        self, file: UploadFile, category: str = "uploads", user_id: str | None = None
    ) -> dict[str, Any]:
        """
        Save uploaded file to media directory with security validations

        Args:
            file: FastAPI UploadFile object
            category: File category for organization
            user_id: ID of user uploading the file

        Returns:
            Dict containing file metadata and storage information
        """

        # Validate file
        file_metadata = await self.validate_file(file)

        # Generate secure filename
        temp_filename = self.generate_secure_filename(file.filename, category)

        # Determine storage path
        category_dir = self.media_root / category
        category_dir.mkdir(exist_ok=True)

        temp_file_path = category_dir / temp_filename

        try:
            # Save file content
            content = await file.read()

            with open(temp_file_path, "wb") as buffer:
                buffer.write(content)

            # Calculate actual file hash
            file_hash = self.calculate_file_hash(temp_file_path)

            # Update filename with actual hash
            final_filename = temp_filename.replace("pending", file_hash)
            final_file_path = category_dir / final_filename

            # Rename file with final name
            temp_file_path.rename(final_file_path)

            # Verify file integrity for Excel files
            if file_metadata["extension"] in [".xlsx", ".xls"]:
                self._verify_excel_file(final_file_path)

            # Prepare response metadata
            file_info = {
                "original_filename": file.filename,
                "stored_filename": final_filename,
                "file_path": str(final_file_path),
                "relative_path": f"{category}/{final_filename}",
                "category": category,
                "size_bytes": final_file_path.stat().st_size,
                "size_mb": round(final_file_path.stat().st_size / (1024 * 1024), 2),
                "file_hash": file_hash,
                "mime_type": file_metadata["mime_type"],
                "extension": file_metadata["extension"],
                "uploaded_at": datetime.now().isoformat(),
                "uploaded_by": user_id,
                "is_valid": True,
            }

            return file_info

        except Exception as e:
            # Clean up on error
            if temp_file_path.exists():
                temp_file_path.unlink()
            if "final_file_path" in locals() and final_file_path.exists():
                final_file_path.unlink()

            raise HTTPException(
                status_code=500, detail=f"Failed to save file: {str(e)}"
            )

    def _is_safe_filename(self, filename: str) -> bool:
        """Check if filename contains only safe characters"""
        # Allow alphanumeric, hyphens, underscores, dots, and spaces
        safe_pattern = re.compile(r"^[a-zA-Z0-9\-_\.\s]+$")
        return bool(safe_pattern.match(filename)) and len(filename) <= 255

    def _detect_mime_from_content(self, file_content: bytes) -> str:
        """
        Detect MIME type from file content using file signatures
        
        Args:
            file_content: Raw file content
            
        Returns:
            MIME type string or empty string if not detected
        """
        if len(file_content) < 4:
            return ""
        
        # Check file signatures
        for signature, mime_type in FILE_SIGNATURES.items():
            if file_content.startswith(signature):
                return mime_type
        
        # Special checks for CSV and text files
        try:
            # Try to decode as text
            text_content = file_content.decode('utf-8')
            
            # Check for CSV patterns
            if '\n' in text_content and (',' in text_content or '\t' in text_content):
                return 'text/csv'
            
            # Default to plain text if it's valid UTF-8
            return 'text/plain'
            
        except UnicodeDecodeError:
            return ""

    async def _perform_content_security_checks(self, file_content: bytes, file_extension: str, filename: str) -> None:
        """
        Perform additional security checks based on file content
        
        Args:
            file_content: Raw file content
            file_extension: File extension
            filename: Original filename
            
        Raises:
            HTTPException: If security checks fail
        """
        
        # Check for malicious patterns in file content
        dangerous_patterns = [
            b'<script',  # JavaScript injection
            b'javascript:',  # JavaScript URLs
            b'vbscript:',  # VBScript URLs
            b'<?php',  # PHP code
            b'<%',  # ASP/JSP code
            b'#!/',  # Shell script shebangs
            b'\x00',  # Null bytes (potential bypass attempts)
        ]
        
        content_lower = file_content.lower()
        for pattern in dangerous_patterns:
            if pattern in content_lower:
                raise HTTPException(
                    status_code=400,
                    detail=f"File contains potentially malicious content"
                )
        
        # XML/Office document specific checks for XXE protection
        if file_extension in ['.xlsx', '.xls', '.xml']:
            await self._check_for_xxe_patterns(file_content)
        
        # Additional checks for specific file types
        if file_extension in ['.csv', '.txt']:
            await self._validate_text_content(file_content)

    async def _check_for_xxe_patterns(self, file_content: bytes) -> None:
        """
        Check for XML External Entity (XXE) attack patterns
        """
        xxe_patterns = [
            b'<!ENTITY',  # Entity definitions
            b'SYSTEM',  # System entity references
            b'file://',  # File protocol
            b'http://',  # HTTP protocol in entities
            b'https://',  # HTTPS protocol in entities
            b'ftp://',  # FTP protocol
        ]
        
        content_lower = file_content.lower()
        for pattern in xxe_patterns:
            if pattern in content_lower:
                # More specific check - only flag if it's in XML context
                if b'<?xml' in content_lower or b'<xml' in content_lower:
                    raise HTTPException(
                        status_code=400,
                        detail="File contains potentially dangerous XML entities"
                    )

    async def _validate_text_content(self, file_content: bytes) -> None:
        """
        Validate text file content for security
        """
        try:
            # Attempt to decode as UTF-8
            text_content = file_content.decode('utf-8')
            
            # Check for excessive line length (potential DoS)
            for line in text_content.split('\n'):
                if len(line) > 10000:  # 10KB per line max
                    raise HTTPException(
                        status_code=400,
                        detail="File contains excessively long lines"
                    )
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=400,
                detail="File contains invalid UTF-8 encoding"
            )

    def _sanitize_filename(self, filename: str) -> str:
        """Sanitize filename by removing/replacing unsafe characters"""
        # Replace spaces with underscores
        sanitized = filename.replace(" ", "_")

        # Remove any characters that aren't alphanumeric, hyphen, or underscore
        sanitized = re.sub(r"[^a-zA-Z0-9\-_]", "", sanitized)

        # Limit length
        return sanitized[:50]  # Max 50 chars for the name part

    def _verify_excel_file(self, file_path: Path) -> None:
        """Verify Excel file with comprehensive security checks"""
        try:
            # First, scan the Excel file for malicious content
            self._scan_excel_security(file_path)
            
            # Try opening with openpyxl using secure configuration
            workbook = load_workbook(
                file_path, 
                read_only=True,        # Read-only mode for security
                data_only=True,        # Ignore formulas, get values only
                keep_links=False       # Disable external links
            )
            
            # Check for suspicious worksheet names or content
            self._validate_excel_structure(workbook)
            
            workbook.close()

            # Also try with pandas to ensure compatibility
            df = pd.read_excel(
                file_path, 
                nrows=5,               # Just read first 5 rows for verification
                engine='openpyxl'      # Use openpyxl engine for consistency
            )

            if df.empty:
                raise ValueError("Excel file appears to be empty")

        except HTTPException:
            # Re-raise our security exceptions
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid Excel file: {str(e)}")

    def _scan_excel_security(self, file_path: Path) -> None:
        """
        Scan Excel file for malicious content including macros and dangerous formulas
        """
        try:
            # Excel files are ZIP archives, scan the internal structure
            with zipfile.ZipFile(file_path, 'r') as zip_file:
                zip_contents = zip_file.namelist()
                
                # Check for macro-enabled content
                macro_indicators = [
                    'xl/vbaProject.bin',     # VBA macros
                    'xl/macrosheets/',       # Macro sheets
                    'xl/dialogsheets/',      # Dialog sheets
                    'word/vbaProject.bin',   # Word macros (if it's actually a Word doc)
                ]
                
                for indicator in macro_indicators:
                    if any(indicator in path for path in zip_contents):
                        raise HTTPException(
                            status_code=400,
                            detail="Excel file contains macros or VBA code, which is not allowed"
                        )
                
                # Scan worksheet XML files for dangerous formulas
                worksheet_files = [f for f in zip_contents if f.startswith('xl/worksheets/') and f.endswith('.xml')]
                
                for worksheet_file in worksheet_files:
                    try:
                        with zip_file.open(worksheet_file) as ws_file:
                            xml_content = ws_file.read()
                            self._scan_xml_content_for_threats(xml_content, worksheet_file)
                    except Exception:
                        # If we can't read a worksheet, it might be suspicious
                        raise HTTPException(
                            status_code=400,
                            detail="Excel file contains unreadable or corrupted worksheet data"
                        )
                
                # Check shared strings for suspicious content
                if 'xl/sharedStrings.xml' in zip_contents:
                    try:
                        with zip_file.open('xl/sharedStrings.xml') as ss_file:
                            xml_content = ss_file.read()
                            self._scan_xml_content_for_threats(xml_content, 'sharedStrings.xml')
                    except Exception:
                        pass  # Not critical if shared strings can't be read

        except zipfile.BadZipFile:
            raise HTTPException(status_code=400, detail="Invalid Excel file format")
        except HTTPException:
            # Re-raise our security exceptions
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to scan Excel file: {str(e)}")

    def _scan_xml_content_for_threats(self, xml_content: bytes, filename: str) -> None:
        """
        Scan XML content for dangerous patterns and formulas
        """
        try:
            # Convert to string for pattern matching
            xml_str = xml_content.decode('utf-8', errors='ignore').lower()
            
            # Dangerous formula patterns
            dangerous_patterns = [
                'cmd',               # Command execution
                'powershell',        # PowerShell
                'system(',           # System calls
                'exec(',             # Execute commands
                'eval(',             # Code evaluation
                'shell(',            # Shell commands
                'hyperlink(',        # Potentially dangerous hyperlinks
                'dde(',              # DDE (Dynamic Data Exchange)
                'document.write',    # JavaScript
                '<script',           # Script tags
                'javascript:',       # JavaScript URLs
                'file://',           # File protocol
                'ftp://',            # FTP protocol
                '\x00',              # Null bytes
            ]
            
            for pattern in dangerous_patterns:
                if pattern in xml_str:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Excel file contains potentially malicious content in {filename}"
                    )
            
            # Parse XML safely using defusedxml to check for XXE
            try:
                ET.fromstring(xml_content)
            except ET.XMLSyntaxError:
                # This might be suspicious if the file seemed valid before
                raise HTTPException(
                    status_code=400,
                    detail=f"Excel file contains malformed XML in {filename}"
                )
            except Exception as e:
                if 'entity' in str(e).lower() or 'dtd' in str(e).lower():
                    raise HTTPException(
                        status_code=400,
                        detail="Excel file contains dangerous XML entities"
                    )
        
        except UnicodeDecodeError:
            # Binary content might be suspicious in XML files
            raise HTTPException(
                status_code=400,
                detail=f"Excel file contains suspicious binary content in {filename}"
            )

    def _validate_excel_structure(self, workbook) -> None:
        """
        Validate Excel workbook structure for security
        """
        try:
            # Check worksheet names for suspicious patterns
            for sheet_name in workbook.sheetnames:
                # Sanitize sheet name
                if not self._is_safe_sheet_name(sheet_name):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Excel file contains suspicious worksheet name: {sheet_name}"
                    )
                
                # Limit number of worksheets to prevent DoS
                if len(workbook.sheetnames) > 50:
                    raise HTTPException(
                        status_code=400,
                        detail="Excel file contains too many worksheets (max 50 allowed)"
                    )
        
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to validate Excel structure: {str(e)}")

    def _is_safe_sheet_name(self, sheet_name: str) -> bool:
        """
        Check if worksheet name is safe
        """
        if not sheet_name or len(sheet_name) > 100:
            return False
        
        # Check for suspicious patterns in sheet names
        dangerous_patterns = [
            'macro', 'vba', 'script', 'cmd', 'powershell', 'system',
            'exec', 'eval', 'shell', '<', '>', '&', '"', "'",
            '\x00', '\r', '\n'
        ]
        
        sheet_lower = sheet_name.lower()
        return not any(pattern in sheet_lower for pattern in dangerous_patterns)

    def get_file_info(
        self, filename: str, category: str = "uploads"
    ) -> dict[str, Any] | None:
        """Get information about a stored file"""
        file_path = self.media_root / category / filename

        if not file_path.exists():
            return None

        stat = file_path.stat()

        return {
            "filename": filename,
            "file_path": str(file_path),
            "relative_path": f"{category}/{filename}",
            "size_bytes": stat.st_size,
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
            "created_at": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "exists": True,
        }

    def delete_file(self, filename: str, category: str = "uploads") -> bool:
        """Safely delete a stored file"""
        file_path = self.media_root / category / filename

        if file_path.exists():
            file_path.unlink()
            return True

        return False


# Global instance
file_upload_service = FileUploadService()
