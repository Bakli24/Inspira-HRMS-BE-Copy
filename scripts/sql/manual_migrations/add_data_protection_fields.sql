-- Add data protection and encryption fields to employees table
-- Run this SQL script to add the new fields for data protection compliance

-- Add data protection fields
ALTER TABLE employees 
ADD COLUMN IF NOT EXISTS national_id VARCHAR(200),
ADD COLUMN IF NOT EXISTS passport_number VARCHAR(200),
ADD COLUMN IF NOT EXISTS driver_license VARCHAR(200),
ADD COLUMN IF NOT EXISTS social_security_number VARCHAR(100),
ADD COLUMN IF NOT EXISTS bank_account_number VARCHAR(300),
ADD COLUMN IF NOT EXISTS bank_routing_number VARCHAR(200),
ADD COLUMN IF NOT EXISTS bank_name VARCHAR(600),
ADD COLUMN IF NOT EXISTS home_address_line1 VARCHAR(600),
ADD COLUMN IF NOT EXISTS home_address_line2 VARCHAR(600),
ADD COLUMN IF NOT EXISTS home_city VARCHAR(300),
ADD COLUMN IF NOT EXISTS home_state VARCHAR(300),
ADD COLUMN IF NOT EXISTS home_postal_code VARCHAR(100),
ADD COLUMN IF NOT EXISTS is_anonymized BOOLEAN DEFAULT FALSE,
ADD COLUMN IF NOT EXISTS anonymized_at TIMESTAMP,
ADD COLUMN IF NOT EXISTS has_legal_hold BOOLEAN DEFAULT FALSE,
ADD COLUMN IF NOT EXISTS date_of_exit DATE;

-- Update existing encrypted fields to accommodate larger encrypted data
-- (Encrypted data is longer than plain text due to base64 encoding)
ALTER TABLE employees 
ALTER COLUMN personal_email TYPE VARCHAR(400),
ALTER COLUMN phone TYPE VARCHAR(100),
ALTER COLUMN mobile TYPE VARCHAR(100),
ALTER COLUMN emergency_contact_name TYPE VARCHAR(400),
ALTER COLUMN emergency_contact_phone TYPE VARCHAR(100),
ALTER COLUMN emergency_contact_relation TYPE VARCHAR(200);

-- Create indexes for data protection and retention queries
CREATE INDEX IF NOT EXISTS idx_employees_retention 
    ON employees(status, date_of_exit, is_anonymized);

CREATE INDEX IF NOT EXISTS idx_employees_data_protection 
    ON employees(is_anonymized, has_legal_hold);

CREATE INDEX IF NOT EXISTS idx_employees_termination 
    ON employees(date_of_exit);

CREATE INDEX IF NOT EXISTS idx_employees_anonymized 
    ON employees(is_anonymized, anonymized_at);

-- Add comments for documentation
COMMENT ON COLUMN employees.national_id IS 'National ID number (encrypted)';
COMMENT ON COLUMN employees.passport_number IS 'Passport number (encrypted)';
COMMENT ON COLUMN employees.driver_license IS 'Driver license number (encrypted)';
COMMENT ON COLUMN employees.social_security_number IS 'SSN (encrypted)';
COMMENT ON COLUMN employees.bank_account_number IS 'Bank account number (encrypted)';
COMMENT ON COLUMN employees.bank_routing_number IS 'Bank routing number (encrypted)';
COMMENT ON COLUMN employees.bank_name IS 'Bank name (encrypted)';
COMMENT ON COLUMN employees.home_address_line1 IS 'Home address line 1 (encrypted)';
COMMENT ON COLUMN employees.home_address_line2 IS 'Home address line 2 (encrypted)';
COMMENT ON COLUMN employees.home_city IS 'Home city (encrypted)';
COMMENT ON COLUMN employees.home_state IS 'Home state (encrypted)';
COMMENT ON COLUMN employees.home_postal_code IS 'Home postal code (encrypted)';
COMMENT ON COLUMN employees.is_anonymized IS 'Whether employee data has been anonymized for privacy';
COMMENT ON COLUMN employees.anonymized_at IS 'Timestamp when data was anonymized';
COMMENT ON COLUMN employees.has_legal_hold IS 'Whether employee data is under legal hold';
COMMENT ON COLUMN employees.date_of_exit IS 'Date when employee left (for retention policies)';

-- Update termination_date to date_of_exit for existing records
UPDATE employees 
SET date_of_exit = termination_date 
WHERE termination_date IS NOT NULL AND date_of_exit IS NULL;