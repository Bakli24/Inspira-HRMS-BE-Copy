-- Add timezone field to employees table
-- This migration adds timezone support for global HRMS deployment

-- Add timezone column to employees table (if not exists)
ALTER TABLE employees
ADD COLUMN IF NOT EXISTS timezone VARCHAR(50);

-- Add comment to explain the field
COMMENT ON COLUMN employees.timezone IS 'Employee personal timezone preference (e.g., "Asia/Kolkata"), overrides location timezone';

-- Create an index for faster timezone-based queries
CREATE INDEX IF NOT EXISTS idx_employees_timezone ON employees(timezone);

-- Sample timezone data for common locations (optional, can be run separately)
-- UPDATE employees SET timezone = 'Asia/Kolkata' WHERE base_location_id IN (SELECT id FROM locations WHERE country_id IN (SELECT id FROM countries WHERE name = 'India'));
-- UPDATE employees SET timezone = 'America/New_York' WHERE base_location_id IN (SELECT id FROM locations WHERE country_id IN (SELECT id FROM countries WHERE name = 'United States'));
-- UPDATE employees SET timezone = 'Europe/London' WHERE base_location_id IN (SELECT id FROM locations WHERE country_id IN (SELECT id FROM countries WHERE name = 'United Kingdom'));
