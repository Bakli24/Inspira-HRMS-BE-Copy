"""Punch records export endpoint"""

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
from src.models.punch import PunchRecord
from src.utils.response_handler import handle_service_errors


router_punch_export = APIRouter()


@router_punch_export.get("/export-punch-records")
@handle_service_errors("Export punch records")
async def export_punch_records(
    employee_codes: str = Query(None, description="Comma-separated employee codes (leave empty for all)"),
    start_date: date = Query(..., description="Start date for export (YYYY-MM-DD)"),
    end_date: date = Query(..., description="End date for export (YYYY-MM-DD)"),
    format: str = Query("csv", regex="^(csv|excel)$", description="Export format: csv or excel"),
    current_user: Employee = Depends(get_current_hr_manager_user),
    session: AsyncSession = Depends(get_async_read_session),
):
    """
    Export detailed punch in/out records for employees
    
    **Access:** HR Manager only
    """
    
    # Validate date range
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be before or equal to end_date"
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
        all_employees = list(all_employees_result.scalars().all())
        
        employee_id_list = [emp.id for emp in all_employees]
        employee_code_map = {emp.id: emp.employee_id for emp in all_employees}
        employee_name_map = {emp.id: f"{emp.first_name} {emp.last_name}" for emp in all_employees}
    
    # Fetch punch records
    if not employee_id_list:
        punch_records = []
    else:
        punch_query = (
            select(PunchRecord)
            .where(
                and_(
                    PunchRecord.employee_id.in_(employee_id_list),
                    PunchRecord.date >= start_date,
                    PunchRecord.date <= end_date
                )
            )
            .order_by(PunchRecord.date, PunchRecord.employee_id)
        )
        
        punch_result = await session.execute(punch_query)
        punch_records = list(punch_result.scalars().all())
    
    # Prepare data for export
    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            "Date",
            "Employee Code",
            "Employee Name",
            "Punch In",
            "Punch Out",
            "Total Hours"
        ])
        
        # Write data rows
        for record in punch_records:
            writer.writerow([
                record.date.strftime("%Y-%m-%d") if record.date else "",
                employee_code_map.get(record.employee_id, "N/A"),
                employee_name_map.get(record.employee_id, "N/A"),
                record.punch_in.strftime("%Y-%m-%d %H:%M:%S") if record.punch_in else "",
                record.punch_out.strftime("%Y-%m-%d %H:%M:%S") if record.punch_out else "",
                str(record.total_hours) if record.total_hours else ""
            ])
        
        output.seek(0)
        filename = f"punch_records_{start_date}_{end_date}.csv"
        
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
        ws.title = "Punch Records"
        
        # Define header style
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        
        # Write header
        headers = [
            "Date", "Employee Code", "Employee Name", "Punch In", "Punch Out", "Total Hours"
        ]
        
        for col_num, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        # Write data rows
        for row_num, record in enumerate(punch_records, 2):
            ws.cell(row=row_num, column=1, value=record.date.strftime("%Y-%m-%d") if record.date else "")
            ws.cell(row=row_num, column=2, value=employee_code_map.get(record.employee_id, "N/A"))
            ws.cell(row=row_num, column=3, value=employee_name_map.get(record.employee_id, "N/A"))
            ws.cell(row=row_num, column=4, value=record.punch_in.strftime("%Y-%m-%d %H:%M:%S") if record.punch_in else "")
            ws.cell(row=row_num, column=5, value=record.punch_out.strftime("%Y-%m-%d %H:%M:%S") if record.punch_out else "")
            ws.cell(row=row_num, column=6, value=float(record.total_hours) if record.total_hours else None)
        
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
        
        filename = f"punch_records_{start_date}_{end_date}.xlsx"
        
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
