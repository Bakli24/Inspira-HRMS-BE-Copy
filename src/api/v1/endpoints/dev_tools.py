"""
Developer tools and utilities endpoints.
For development and testing purposes only.
"""

import json
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_active_user
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.file_upload import ShiftScheduleUpload, UploadedFile
from src.utils.file_upload import file_upload_service
from src.utils.response_handler import handle_db_transaction, APIResponse, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/dev", tags=["Developer Tools"])


@router.post("/upload-excel")
@handle_db_transaction(commit_transaction=True, success_message="Excel file uploaded successfully")
@handle_service_errors("Upload Excel file")
async def upload_excel_file(
    file: UploadFile = File(...),
    category: str = Form(default="uploads"),
    description: str | None = Form(default=None),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_active_user),
):
    """
    Upload Excel file with validation and secure storage.

    This endpoint provides a developer-friendly way to upload Excel files
    with proper sanitization, validation, and audit tracking.

    Args:
        file: Excel file to upload (.xlsx, .xls)
        category: File category (default: "uploads", use "shifts" for shift schedules)
        description: Optional description for the upload
        current_user: Authenticated user (from JWT token)

    Returns:
        JSON response with file metadata and storage information
    """

    # Validate input parameters
    validate.validate_required_field(file, "File")
    validate.validate_required_field(category, "Category")
    
    # Save file using the upload service
    file_info = await file_upload_service.save_file(
        file=file, category=category, user_id=str(current_user.id)
    )
    
    # Create database record for audit tracking
    uploaded_file = UploadedFile(
            original_filename=file_info["original_filename"],
            stored_filename=file_info["stored_filename"],
            file_hash=file_info["file_hash"],
            file_path=file_info["file_path"],
            relative_path=file_info["relative_path"],
            category=file_info["category"],
            mime_type=file_info["mime_type"],
            file_extension=file_info["extension"],
            size_bytes=file_info["size_bytes"],
            size_mb=file_info["size_mb"],
            uploaded_by=current_user.id,
            file_metadata=json.dumps(
                {
                    "description": description,
                    "upload_method": "dev_tools_api",
                    "client_info": "Developer Upload Utility",
                }
            ),
        )
    
    db.add(uploaded_file)
    await db.commit()
    await db.refresh(uploaded_file)
    
    # If this is a shift schedule, create additional tracking record
    if category == "shifts":
        shift_upload = ShiftScheduleUpload(
            file_id=uploaded_file.id,
            uploaded_by=current_user.id,
            import_status="pending",
        )
        db.add(shift_upload)
        await db.commit()
        await db.refresh(shift_upload)
        
        file_info["shift_upload_id"] = str(shift_upload.id)

        # Add database ID to response
        file_info["database_id"] = str(uploaded_file.id)
        file_info["uploaded_by"] = {
            "id": str(current_user.id),
            "name": current_user.full_name,
            "employee_id": current_user.employee_id,
        }

    # Success response
    return {
        "file": file_info,
        "audit": {
            "tracked_in_database": True,
            "secure_storage": True,
            "filename_sanitized": True,
            "content_validated": True,
        },
    }


@router.get("/uploads")
@handle_service_errors("List uploaded files")
async def list_uploaded_files(
    category: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_active_user),
):
    """
    List uploaded files with filtering and pagination.

    Args:
        category: Filter by file category (shifts, uploads, etc.)
        limit: Maximum number of files to return
        offset: Number of files to skip (for pagination)
        current_user: Authenticated user

    Returns:
        List of uploaded files with metadata
    """

    # Validate pagination parameters
    validate.validate_non_negative_number(limit, "Limit")
    validate.validate_non_negative_number(offset, "Offset")
    
    # Build query
    query = select(UploadedFile).where(UploadedFile.is_active == True)
    
    if category:
        query = query.where(UploadedFile.category == category)
    
    # Add pagination
    query = (
        query.offset(offset).limit(limit).order_by(UploadedFile.uploaded_at.desc())
    )
    
    # Execute query
    result = await db.execute(query)
    files = result.scalars().all()
    
    # Format response
    files_data = []
    for file in files:
        files_data.append(
            {
                "id": str(file.id),
                "original_filename": file.original_filename,
                "stored_filename": file.stored_filename,
                    "category": file.category,
                    "size": file.display_size,
                    "uploaded_at": file.uploaded_at.isoformat(),
                    "is_processed": file.is_processed,
                    "processing_status": file.processing_status,
                    "file_exists": file.file_exists,
                    "relative_path": file.relative_path,
                }
            )

    page = (offset // limit) + 1 if limit > 0 else 1
    return APIResponse.paginated(
        data=files_data,
        total=len(files_data),
        page=page,
        page_size=limit,
        message="Uploaded files retrieved successfully"
    )


@router.get("/uploads/{file_id}")
async def get_file_details(
    file_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_active_user),
):
    """
    Get detailed information about a specific uploaded file.

    Args:
        file_id: UUID of the uploaded file
        current_user: Authenticated user

    Returns:
        Detailed file information including processing status
    """

    try:
        # Get file from database
        result = await db.execute(
            select(UploadedFile).where(UploadedFile.id == file_id)
        )
        file = result.scalar_one_or_none()

        if not file:
            raise HTTPException(status_code=404, detail="File not found")

        # Build detailed response
        file_details = {
            "id": str(file.id),
            "original_filename": file.original_filename,
            "stored_filename": file.stored_filename,
            "file_hash": file.file_hash,
            "category": file.category,
            "mime_type": file.mime_type,
            "file_extension": file.file_extension,
            "size_bytes": file.size_bytes,
            "size_mb": file.size_mb,
            "display_size": file.display_size,
            "uploaded_at": file.uploaded_at.isoformat(),
            "is_valid": file.is_valid,
            "is_processed": file.is_processed,
            "processing_status": file.processing_status,
            "processing_error": file.processing_error,
            "processed_at": (
                file.processed_at.isoformat() if file.processed_at else None
            ),
            "file_exists": file.file_exists,
            "relative_path": file.relative_path,
            "metadata": json.loads(file.file_metadata) if file.file_metadata else None,
            "is_excel_file": file.is_excel_file,
        }

        # If this is a shift file, get additional details
        if file.category == "shifts":
            shift_result = await db.execute(
                select(ShiftScheduleUpload).where(
                    ShiftScheduleUpload.file_id == file.id
                )
            )
            shift_upload = shift_result.scalar_one_or_none()

            if shift_upload:
                file_details["shift_schedule"] = {
                    "id": str(shift_upload.id),
                    "schedule_period": shift_upload.display_period,
                    "import_status": shift_upload.import_status,
                    "total_employees": shift_upload.total_employees,
                    "total_assignments": shift_upload.total_assignments,
                    "success_rate": shift_upload.success_rate,
                    "import_started_at": (
                        shift_upload.import_started_at.isoformat()
                        if shift_upload.import_started_at
                        else None
                    ),
                    "import_completed_at": (
                        shift_upload.import_completed_at.isoformat()
                        if shift_upload.import_completed_at
                        else None
                    ),
                }

        return JSONResponse(status_code=200, content=file_details)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get file details: {str(e)}"
        )


@router.delete("/uploads/{file_id}")
async def delete_uploaded_file(
    file_id: str,
    reason: str | None = Form(default="Deleted via dev tools"),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_active_user),
):
    """
    Soft delete an uploaded file (marks as inactive but keeps record).

    Args:
        file_id: UUID of the file to delete
        reason: Reason for deletion
        current_user: Authenticated user

    Returns:
        Confirmation of deletion
    """

    try:
        # Get file from database
        result = await db.execute(
            select(UploadedFile).where(UploadedFile.id == file_id)
        )
        file = result.scalar_one_or_none()

        if not file:
            raise HTTPException(status_code=404, detail="File not found")

        # Soft delete (mark as inactive)
        file.is_active = False
        file.deleted_at = datetime.utcnow()
        file.deleted_by = current_user.id
        file.deletion_reason = reason

        await db.commit()

        # Optionally delete physical file
        file_upload_service.delete_file(file.stored_filename, file.category)

        return JSONResponse(
            status_code=200,
            content={
                "success": True,
                "message": "File deleted successfully",
                "file_id": file_id,
                "deleted_at": file.deleted_at.isoformat(),
                "deleted_by": current_user.full_name,
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete file: {str(e)}")


@router.get("/system-info")
async def get_system_info(current_user: Employee = Depends(get_current_active_user)):
    """
    Get system information for development purposes.

    Returns:
        System configuration and status information
    """

    from pathlib import Path

    from src.core.config import get_settings

    settings = get_settings()
    media_path = Path(settings.media_root)

    return JSONResponse(
        status_code=200,
        content={
            "media_configuration": {
                "media_root": settings.media_root,
                "max_file_size_mb": settings.max_file_size_mb,
                "max_file_size_bytes": settings.max_file_size_bytes,
                "allowed_extensions": settings.allowed_file_extensions,
            },
            "directory_status": {
                "media_root_exists": media_path.exists(),
                "uploads_dir_exists": (media_path / "uploads").exists(),
                "shifts_dir_exists": (media_path / "shifts").exists(),
                "temp_dir_exists": (media_path / "temp").exists(),
            },
            "user_info": {
                "id": str(current_user.id),
                "name": current_user.full_name,
                "employee_id": current_user.employee_id,
                "is_admin": current_user.is_admin,
                "is_hr": current_user.is_hr,
            },
        },
    )
