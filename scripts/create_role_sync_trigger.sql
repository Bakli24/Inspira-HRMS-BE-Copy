-- Database trigger to automatically sync employee role boolean flags
-- This ensures that any change to employee_roles table updates the corresponding boolean flags

-- Create or replace the trigger function
CREATE OR REPLACE FUNCTION sync_employee_role_flags()
RETURNS TRIGGER AS $$
DECLARE
    emp_id UUID;
    role_record RECORD;
BEGIN
    -- Determine which employee to sync
    IF TG_OP = 'INSERT' THEN
        emp_id := NEW.employee_id;
    ELSIF TG_OP = 'UPDATE' THEN
        emp_id := NEW.employee_id;
        -- Also sync old employee if employee_id changed
        IF OLD.employee_id != NEW.employee_id THEN
            PERFORM sync_single_employee_flags(OLD.employee_id);
        END IF;
    ELSIF TG_OP = 'DELETE' THEN
        emp_id := OLD.employee_id;
    END IF;

    -- Sync the flags for the affected employee
    PERFORM sync_single_employee_flags(emp_id);
    
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

-- Helper function to sync flags for a single employee
CREATE OR REPLACE FUNCTION sync_single_employee_flags(target_employee_id UUID)
RETURNS void AS $$
DECLARE
    role_record RECORD;
    new_is_hr BOOLEAN := false;
    new_is_manager BOOLEAN := false;
    new_is_admin BOOLEAN := false;
    new_is_finance BOOLEAN := false;
BEGIN
    -- Get all active roles for the employee
    FOR role_record IN 
        SELECT r.name
        FROM employee_roles er
        JOIN roles r ON er.role_id = r.id
        WHERE er.employee_id = target_employee_id 
        AND er.is_active = true
        AND r.is_active = true
    LOOP
        -- Apply role-based flags
        CASE LOWER(role_record.name)
            -- HR Manager roles
            WHEN 'hr_manager', 'hr_head', 'hr_director' THEN
                new_is_hr := true;
                new_is_manager := true;
            
            -- HR roles
            WHEN 'hr', 'hr_user', 'hr_assistant' THEN
                new_is_hr := true;
            
            -- Management roles
            WHEN 'manager', 'team_lead', 'project_manager', 'department_head' THEN
                new_is_manager := true;
            
            -- Admin roles
            WHEN 'admin', 'super_admin', 'system_admin' THEN
                new_is_admin := true;
            
            -- Finance roles
            WHEN 'finance_manager', 'finance_head' THEN
                new_is_finance := true;
                new_is_manager := true;
            WHEN 'finance', 'accountant' THEN
                new_is_finance := true;
            
            -- Executive roles
            WHEN 'ceo', 'cto', 'director' THEN
                new_is_admin := true;
                new_is_manager := true;
            WHEN 'cfo' THEN
                new_is_admin := true;
                new_is_manager := true;
                new_is_finance := true;
            
            ELSE
                NULL; -- Unknown role, no action
        END CASE;
    END LOOP;

    -- Update the employee's boolean flags
    UPDATE employees 
    SET 
        is_hr = new_is_hr,
        is_manager = new_is_manager,
        is_admin = new_is_admin,
        is_finance = new_is_finance,
        updated_at = CURRENT_TIMESTAMP
    WHERE id = target_employee_id;
    
    RAISE NOTICE 'Synced flags for employee %: hr=%, manager=%, admin=%, finance=%', 
        target_employee_id, new_is_hr, new_is_manager, new_is_admin, new_is_finance;
END;
$$ LANGUAGE plpgsql;

-- Create the trigger on employee_roles table
DROP TRIGGER IF EXISTS trigger_sync_employee_role_flags ON employee_roles;
CREATE TRIGGER trigger_sync_employee_role_flags
    AFTER INSERT OR UPDATE OR DELETE ON employee_roles
    FOR EACH ROW
    EXECUTE FUNCTION sync_employee_role_flags();

-- Also create a utility function to manually sync all employees
CREATE OR REPLACE FUNCTION sync_all_employee_role_flags()
RETURNS TABLE(employee_id UUID, employee_name TEXT, synced_flags TEXT) AS $$
DECLARE
    emp_record RECORD;
    flag_summary TEXT;
BEGIN
    FOR emp_record IN 
        SELECT id, first_name, last_name, email
        FROM employees 
        WHERE is_active = true
    LOOP
        -- Sync this employee
        PERFORM sync_single_employee_flags(emp_record.id);
        
        -- Get the updated flags for reporting
        SELECT CONCAT('HR:', is_hr, ' MGR:', is_manager, ' ADM:', is_admin, ' FIN:', is_finance)
        INTO flag_summary
        FROM employees 
        WHERE id = emp_record.id;
        
        -- Return the result
        employee_id := emp_record.id;
        employee_name := emp_record.first_name || ' ' || emp_record.last_name || ' (' || emp_record.email || ')';
        synced_flags := flag_summary;
        
        RETURN NEXT;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- Grant permissions
GRANT EXECUTE ON FUNCTION sync_employee_role_flags() TO PUBLIC;
GRANT EXECUTE ON FUNCTION sync_single_employee_flags(UUID) TO PUBLIC;
GRANT EXECUTE ON FUNCTION sync_all_employee_role_flags() TO PUBLIC;

-- Log the installation
DO $$
BEGIN
    RAISE NOTICE 'Employee Role Sync Trigger installed successfully!';
    RAISE NOTICE 'From now on, any changes to employee_roles will automatically update boolean flags.';
    RAISE NOTICE 'Use SELECT * FROM sync_all_employee_role_flags() to manually sync all employees.';
END $$;