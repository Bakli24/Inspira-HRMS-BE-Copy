-- Performance Indexes for HRMS Database
-- Execute these indexes to improve query performance

-- Employee table indexes
CREATE INDEX IF NOT EXISTS idx_employee_department_status 
ON employees(department_id, status) 
WHERE is_active = true;

CREATE INDEX IF NOT EXISTS idx_employee_manager_active 
ON employees(manager_l1_id) 
WHERE is_active = true;

CREATE INDEX IF NOT EXISTS idx_employee_email_active 
ON employees(email) 
WHERE is_active = true;

CREATE INDEX IF NOT EXISTS idx_employee_id_active 
ON employees(employee_id) 
WHERE is_active = true;

CREATE INDEX IF NOT EXISTS idx_employee_search_names 
ON employees(first_name, last_name) 
WHERE is_active = true;

-- Leave application indexes
CREATE INDEX IF NOT EXISTS idx_leave_employee_date 
ON leave_applications(employee_id, start_date, end_date);

CREATE INDEX IF NOT EXISTS idx_leave_status_date 
ON leave_applications(status, start_date);

CREATE INDEX IF NOT EXISTS idx_leave_employee_status 
ON leave_applications(employee_id, status);

-- Attendance table indexes
CREATE INDEX IF NOT EXISTS idx_attendance_employee_date 
ON attendance_records(employee_id, attendance_date);

CREATE INDEX IF NOT EXISTS idx_attendance_date_status 
ON attendance_records(attendance_date, attendance_status);

-- Punch records indexes
CREATE INDEX IF NOT EXISTS idx_punch_employee_date 
ON punch_records(employee_id, date);

CREATE INDEX IF NOT EXISTS idx_punch_date_range 
ON punch_records(date, punch_in, punch_out);

-- Workflow instance indexes
CREATE INDEX IF NOT EXISTS idx_workflow_requester_status 
ON workflow_instances(requester_id, current_status);

CREATE INDEX IF NOT EXISTS idx_workflow_type_status 
ON workflow_instances(workflow_definition_id, current_status);

-- Department hierarchy indexes
CREATE INDEX IF NOT EXISTS idx_department_head_active 
ON departments(department_head_id) 
WHERE is_active = true;

-- Employee role indexes
CREATE INDEX IF NOT EXISTS idx_employee_role_active 
ON employee_roles(employee_id, role_id) 
WHERE is_active = true;

-- Shift mapping indexes
CREATE INDEX IF NOT EXISTS idx_shift_mapping_employee 
ON employee_shift_mappings(employee_id, effective_from) 
WHERE is_active = true;

-- Audit log indexes for performance monitoring
CREATE INDEX IF NOT EXISTS idx_audit_employee_action_date 
ON audit_logs(employee_id, action, created_at);

CREATE INDEX IF NOT EXISTS idx_audit_module_date 
ON audit_logs(module, created_at);

-- Comp-off balance indexes
CREATE INDEX IF NOT EXISTS idx_compoff_employee_available 
ON comp_off_balances(employee_id, credits_available) 
WHERE credits_available > 0;

CREATE INDEX IF NOT EXISTS idx_compoff_expires_date 
ON comp_off_balances(expires_on) 
WHERE credits_available > 0;