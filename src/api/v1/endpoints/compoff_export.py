"""Comp-off export endpoint"""

from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
import io
import csv

from src.api.v1.dependencies.auth import get_current_hr_manager_user
from src.db.database import get_async_read_session
from src.models.employee import Employee
from src.models.leave import LeaveApplication, LeaveType
from src.utils.response_handler import handle_service_errors


router_compoff = APIRouter()


@router_compoff.get("/export-compoff-records")
@handle_service_errors("Export comp-off records")
async def export_compoff_records(
    employee_codes: str = Query(None, description="Comma-separated employee codes (leave empty for all)"),
    start_date: date = Query(..., description="Start date for export (YYYY-MM-DD)"),
    end_date: date = Query(..., description="End date for export (YYYY-MM-DD)"),
    format: str = Query("csv", regex="^(csv|excel)$", description="Export format: csv or excel"),
    current_user: Employee = Depends(get_current_hr_manager_user),
    session: AsyncSession = Depends(get_async_read_session),
):
    """
    Export comp-off records showing who earned and who used comp-offs
    
    **Access:** HR Manager only (requires both is_hr and is_manager to be True)
    
    **Parameters:**
    - employee_codes: Comma-separated employee codes (e.g., "IEIPL2708,IEIPL2709") or leave empty for all
    - start_date: Start date (YYYY-MM-DD)
    - end_date: End date (YYYY-MM-DD)
    - format: Export format (csv or excel)
    
    **Returns:**
    - CSV or Excel file with comp-off records (earned and used)
    """
    
    # Validate date range
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be before or equal to end_date"
        )
    
    # Get comp-off leave type
    compoff_type_query = select(LeaveType).where(LeaveType.name == "Compensatory Off")
    compoff_type_result = await session.execute(compoff_type_query)
    compoff_type = compoff_type_result.scalar_one_or_none()
    
    if not compoff_type:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comp Off leave type not found in the system"
        )
    
    # Parse employee codes
    employee_id_list = []
    if employee_codes:
        codes = [code.strip().upper() for code in employee_codes.split(",") if code.strip()]
        
        # Fetch employees by codes
        employee_query = select(Employee).where(
            func.upper(Employee.employee_id).in_(codes)
        )
        employee_result = await session.execute(employee_query)
        employees = employee_result.scalars().all()
        
        if not employees:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No employees found with the provided codes"
            )
        
        employee_id_list = [emp.id for emp in employees]
        employee_code_map = {emp.id: emp.employee_id for emp in employees}
        employee_name_map = {emp.id: f"{emp.first_name} {emp.last_name}" for emp in employees}
    else:
        # Get all employees
        all_employees_query = select(Employee).where(Employee.is_active == True)
        all_employees_result = await session.execute(all_employees_query)
        all_employees = all_employees_result.scalars().all()
        
        employee_id_list = [emp.id for emp in all_employees]
        employee_code_map = {emp.id: emp.employee_id for emp in all_employees}
        employee_name_map = {emp.id: f"{emp.first_name} {emp.last_name}" for emp in all_employees}
    
    # If no employees at all, return empty data early
    if not employee_id_list:
        compoff_records = []
    else:
        # Fetch comp-off leave applications (both earned and used)
        compoff_query = (
            select(LeaveApplication)
            .where(
                and_(
                    LeaveApplication.employee_id.in_(employee_id_list),
                    LeaveApplication.leave_type_id == compoff_type.id,
                    LeaveApplication.start_date >= start_date,
                    LeaveApplication.start_date <= end_date,
                    LeaveApplication.is_active == True
                )
            )
            .order_by(LeaveApplication.start_date, LeaveApplication.employee_id)
        )
        
        compoff_result = await session.execute(compoff_query)
        compoff_records = compoff_result.scalars().all()
    
    # Note: We don't raise an error if no records found - we'll return an empty file with headers
    
    # Prepare data for export
    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            "Date",
            "Employee Code",
            "Employee Name",
            "Transaction Type",
            "Days",
            "Status",
            "Reason"
        ])
        
        # Write data rows (if any)
        for record in compoff_records:
            # Determine transaction type based on reason
            transaction_type = "Earned" if "earned" in (record.reason or "").lower() or "working on" in (record.reason or "").lower() else "Used"
            
            writer.writerow([
                record.start_date.strftime("%Y-%m-%d"),
                employee_code_map.get(record.employee_id, "N/A"),
                employee_name_map.get(record.employee_id, "N/A"),
                transaction_type,
                str(record.working_days) if record.working_days else "",
                record.status.value if record.status else "",
                (record.reason or "")[:100]  # Limit reason to 100 chars
            ])
        
        output.seek(0)
        filename = f"compoff_records_{start_date}_{end_date}.csv"
        
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    
    else:  # Excel format
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Excel export not available. Please use CSV format."
            )
        
        # Create workbook
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Comp-Off Records"
        
        # Define header style
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        
        # Write header
        headers = [
            "Date", "Employee Code", "Employee Name", "Transaction Type", "Days", "Status", "Reason"
        ]
        
        for col_num, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        # Write data rows (if any)
        for row_num, record in enumerate(compoff_records, 2):
            # Determine transaction type
            transaction_type = "Earned" if "earned" in (record.reason or "").lower() or "working on" in (record.reason or "").lower() else "Used"
            
            ws.cell(row=row_num, column=1, value=record.start_date.strftime("%Y-%m-%d"))
            ws.cell(row=row_num, column=2, value=employee_code_map.get(record.employee_id, "N/A"))
            ws.cell(row=row_num, column=3, value=employee_name_map.get(record.employee_id, "N/A"))
            ws.cell(row=row_num, column=4, value=transaction_type)
            ws.cell(row=row_num, column=5, value=float(record.working_days) if record.working_days else None)
            ws.cell(row=row_num, column=6, value=record.status.value if record.status else "")
            ws.cell(row=row_num, column=7, value=(record.reason or "")[:100])
        
        # Auto-adjust column widths
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
        
        # Save to BytesIO
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        
        filename = f"compoff_records_{start_date}_{end_date}.xlsx"
        
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

