"""
File upload utilities for secure file handling and storage.
Provides sanitization, validation, and industry-standard naming conventions.
"""

import os
import re
import hashlib
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
from uuid import uuid4

import pandas as pd
from fastapi import UploadFile, HTTPException
from openpyxl import load_workbook

from src.core.config import get_settings


class FileUploadService:
    """Service for handling secure file uploads with validation and sanitization"""
    
    def __init__(self):
        self.settings = get_settings()
        self.media_root = Path(self.settings.media_root)
        
    def validate_file(self, file: UploadFile) -> Dict[str, Any]:
        """
        Validate uploaded file for security and format compliance
        
        Args:
            file: FastAPI UploadFile object
            
        Returns:
            Dict containing file metadata and validation results
            
        Raises:
            HTTPException: If file validation fails
        """
        
        # Check file size
        if hasattr(file, 'size') and file.size:
            if file.size > self.settings.max_file_size_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"File size ({file.size / (1024*1024):.1f}MB) exceeds maximum allowed size ({self.settings.max_file_size_mb}MB)"
                )
        
        # Check file extension
        file_extension = Path(file.filename).suffix.lower()
        if file_extension not in self.settings.allowed_file_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"File type '{file_extension}' not allowed. Allowed types: {', '.join(self.settings.allowed_file_extensions)}"
            )
        
        # Validate filename
        if not self._is_safe_filename(file.filename):
            raise HTTPException(
                status_code=400,
                detail="Invalid filename. Use only alphanumeric characters, hyphens, underscores, and dots."
            )
        
        # Check MIME type
        expected_mime = mimetypes.guess_type(file.filename)[0]
        if not expected_mime:
            raise HTTPException(
                status_code=400,
                detail="Unable to determine file type"
            )
        
        return {
            'filename': file.filename,
            'extension': file_extension,
            'mime_type': expected_mime,
            'size': getattr(file, 'size', 0)
        }
    
    def generate_secure_filename(self, original_filename: str, category: str = "uploads") -> str:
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
    
    async def save_file(self, file: UploadFile, category: str = "uploads", user_id: Optional[str] = None) -> Dict[str, Any]:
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
        file_metadata = self.validate_file(file)
        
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
            if file_metadata['extension'] in ['.xlsx', '.xls']:
                self._verify_excel_file(final_file_path)
            
            # Prepare response metadata
            file_info = {
                'original_filename': file.filename,
                'stored_filename': final_filename,
                'file_path': str(final_file_path),
                'relative_path': f"{category}/{final_filename}",
                'category': category,
                'size_bytes': final_file_path.stat().st_size,
                'size_mb': round(final_file_path.stat().st_size / (1024 * 1024), 2),
                'file_hash': file_hash,
                'mime_type': file_metadata['mime_type'],
                'extension': file_metadata['extension'],
                'uploaded_at': datetime.now().isoformat(),
                'uploaded_by': user_id,
                'is_valid': True
            }
            
            return file_info
            
        except Exception as e:
            # Clean up on error
            if temp_file_path.exists():
                temp_file_path.unlink()
            if 'final_file_path' in locals() and final_file_path.exists():
                final_file_path.unlink()
            
            raise HTTPException(
                status_code=500,
                detail=f"Failed to save file: {str(e)}"
            )
    
    def _is_safe_filename(self, filename: str) -> bool:
        """Check if filename contains only safe characters"""
        # Allow alphanumeric, hyphens, underscores, dots, and spaces
        safe_pattern = re.compile(r'^[a-zA-Z0-9\-_\.\s]+$')
        return bool(safe_pattern.match(filename)) and len(filename) <= 255
    
    def _sanitize_filename(self, filename: str) -> str:
        """Sanitize filename by removing/replacing unsafe characters"""
        # Replace spaces with underscores
        sanitized = filename.replace(' ', '_')
        
        # Remove any characters that aren't alphanumeric, hyphen, or underscore
        sanitized = re.sub(r'[^a-zA-Z0-9\-_]', '', sanitized)
        
        # Limit length
        return sanitized[:50]  # Max 50 chars for the name part
    
    def _verify_excel_file(self, file_path: Path) -> None:
        """Verify Excel file can be opened and contains expected structure"""
        try:
            # Try opening with openpyxl first
            workbook = load_workbook(file_path, read_only=True)
            workbook.close()
            
            # Also try with pandas to ensure compatibility
            df = pd.read_excel(file_path, nrows=5)  # Just read first 5 rows for verification
            
            if df.empty:
                raise ValueError("Excel file appears to be empty")
                
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid Excel file: {str(e)}"
            )
    
    def get_file_info(self, filename: str, category: str = "uploads") -> Optional[Dict[str, Any]]:
        """Get information about a stored file"""
        file_path = self.media_root / category / filename
        
        if not file_path.exists():
            return None
        
        stat = file_path.stat()
        
        return {
            'filename': filename,
            'file_path': str(file_path),
            'relative_path': f"{category}/{filename}",
            'size_bytes': stat.st_size,
            'size_mb': round(stat.st_size / (1024 * 1024), 2),
            'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat(),
            'modified_at': datetime.fromtimestamp(stat.st_mtime).isoformat(),
            'exists': True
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