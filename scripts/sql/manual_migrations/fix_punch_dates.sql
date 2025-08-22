-- Fix punch record dates for night shifts
-- For night shift punches that happen in early morning hours (before noon),
-- the date should be set to the previous day (correct shift date)

-- Backup the current data first
CREATE TABLE IF NOT EXISTS punch_records_backup AS 
SELECT * FROM punch_records WHERE date = '2025-08-08';

-- Fix the date for night shift records
-- If punch_in is in early morning hours (IST) but date is showing the calendar day
-- Update it to show the correct shift date (previous day)
UPDATE punch_records 
SET date = '2025-08-07'
WHERE date = '2025-08-08' 
  AND punch_in AT TIME ZONE 'Asia/Kolkata' < '2025-08-08 12:00:00'::timestamp;

-- Verify the fix
SELECT 
    punch_id,
    date as shift_date,
    punch_in AT TIME ZONE 'Asia/Kolkata' as punch_in_ist,
    punch_out AT TIME ZONE 'Asia/Kolkata' as punch_out_ist,
    CASE 
        WHEN punch_in AT TIME ZONE 'Asia/Kolkata' < (date + interval '1 day')::timestamp + interval '12 hours' 
        THEN 'Night shift - correct date'
        ELSE 'Regular shift'
    END as shift_type
FROM punch_records 
WHERE employee_id = 'ee7476f5-a095-4019-a3b2-5835b0408018'
ORDER BY created_at DESC;