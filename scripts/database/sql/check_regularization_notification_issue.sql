-- =====================================================================================================================
-- REGULARIZATION REQUEST DISCREPANCY CHECK SCRIPT
-- =====================================================================================================================
-- Purpose: Identify regularization requests that are in PENDING status but their corresponding
--          notifications in the inbox are marked as actioned/closed
--
-- Issue: This indicates a synchronization problem where managers have closed notifications
--        but the regularization request status was not updated from PENDING to APPROVED/REJECTED
--
-- Usage: Run this script directly on the database to find current discrepancies
--        psql -U postgres -d InspiraHRDB-PROD -f check_regularization_notification_discrepancies.sql
-- =====================================================================================================================

\echo '===================================================================================================='
\echo 'REGULARIZATION REQUEST & NOTIFICATION DISCREPANCY REPORT'
\echo '===================================================================================================='
\echo ''

-- =====================================================================================================================
-- 1. SUMMARY: Total Count of Discrepancies
-- =====================================================================================================================
\echo '1. SUMMARY'
\echo '----------------------------------------------------------------------------------------------------'

SELECT
    COUNT(DISTINCT rr.id) AS total_discrepancies,
    'Regularization requests with PENDING status but ACTIONED notifications' AS description
FROM regularization_requests rr
JOIN approval_requests ar ON rr.approval_request_id = ar.id
JOIN notifications n ON n.approval_request_id = ar.id
WHERE rr.status = 'PENDING'
  AND n.is_actioned = true;

\echo ''
\echo ''

-- =====================================================================================================================
-- 2. BREAKDOWN BY REASON CODE
-- =====================================================================================================================
\echo '2. BREAKDOWN BY REASON CODE'
\echo '----------------------------------------------------------------------------------------------------'

SELECT
    rr.reason_code,
    COUNT(DISTINCT rr.id) AS count
FROM regularization_requests rr
JOIN approval_requests ar ON rr.approval_request_id = ar.id
JOIN notifications n ON n.approval_request_id = ar.id
WHERE rr.status = 'PENDING'
  AND n.is_actioned = true
GROUP BY rr.reason_code
ORDER BY count DESC;

\echo ''
\echo ''

-- =====================================================================================================================
-- 3. BREAKDOWN BY MANAGER
-- =====================================================================================================================
\echo '3. AFFECTED MANAGERS (Top 20)'
\echo '----------------------------------------------------------------------------------------------------'

SELECT
    mgr.employee_id AS manager_code,
    mgr.first_name || ' ' || mgr.last_name AS manager_name,
    mgr.email AS manager_email,
    COUNT(DISTINCT rr.id) AS pending_requests_with_actioned_notifications
FROM regularization_requests rr
JOIN approval_requests ar ON rr.approval_request_id = ar.id
JOIN notifications n ON n.approval_request_id = ar.id
JOIN employees mgr ON rr.approver_id = mgr.id
WHERE rr.status = 'PENDING'
  AND n.is_actioned = true
GROUP BY mgr.id, mgr.employee_id, mgr.first_name, mgr.last_name, mgr.email
ORDER BY pending_requests_with_actioned_notifications DESC
LIMIT 20;

\echo ''
\echo ''

-- =====================================================================================================================
-- 4. BREAKDOWN BY EMPLOYEE
-- =====================================================================================================================
\echo '4. AFFECTED EMPLOYEES (Top 20)'
\echo '----------------------------------------------------------------------------------------------------'

SELECT
    emp.employee_id AS employee_code,
    emp.first_name || ' ' || emp.last_name AS employee_name,
    emp.email AS employee_email,
    mgr.first_name || ' ' || mgr.last_name AS manager_name,
    COUNT(DISTINCT rr.id) AS pending_requests_count
FROM regularization_requests rr
JOIN approval_requests ar ON rr.approval_request_id = ar.id
JOIN notifications n ON n.approval_request_id = ar.id
JOIN employees emp ON rr.employee_id = emp.id
JOIN employees mgr ON rr.approver_id = mgr.id
WHERE rr.status = 'PENDING'
  AND n.is_actioned = true
GROUP BY emp.id, emp.employee_id, emp.first_name, emp.last_name, emp.email, mgr.first_name, mgr.last_name
ORDER BY pending_requests_count DESC
LIMIT 20;

\echo ''
\echo ''

-- =====================================================================================================================
-- 5. DETAILED LIST OF ALL DISCREPANCIES (First 50 records)
-- =====================================================================================================================
\echo '5. DETAILED DISCREPANCY LIST (Showing first 50 records, sorted by most recent)'
\echo '----------------------------------------------------------------------------------------------------'

SELECT
    rr.id AS regularization_id,
    TO_CHAR(rr.regularization_date, 'YYYY-MM-DD') AS reg_date,
    rr.reason_code,
    rr.status AS reg_status,
    TO_CHAR(rr.submitted_at, 'YYYY-MM-DD HH24:MI:SS') AS submitted_at,
    emp.employee_id AS emp_code,
    emp.first_name || ' ' || emp.last_name AS employee_name,
    emp.email AS employee_email,
    mgr.employee_id AS mgr_code,
    mgr.first_name || ' ' || mgr.last_name AS manager_name,
    mgr.email AS manager_email,
    ar.id AS approval_req_id,
    ar.status AS approval_status,
    n.id AS notification_id,
    n.is_actioned AS notification_is_actioned,
    TO_CHAR(n.actioned_at, 'YYYY-MM-DD HH24:MI:SS') AS notification_actioned_at
FROM regularization_requests rr
JOIN approval_requests ar ON rr.approval_request_id = ar.id
JOIN notifications n ON n.approval_request_id = ar.id
JOIN employees emp ON rr.employee_id = emp.id
JOIN employees mgr ON rr.approver_id = mgr.id
WHERE rr.status = 'PENDING'
  AND n.is_actioned = true
ORDER BY rr.submitted_at DESC
LIMIT 50;

\echo ''
\echo ''

-- =====================================================================================================================
-- 6. AGE ANALYSIS: How old are these pending requests?
-- =====================================================================================================================
\echo '6. AGE ANALYSIS: How long have these requests been pending?'
\echo '----------------------------------------------------------------------------------------------------'

WITH age_data AS (
    SELECT
        rr.id,
        EXTRACT(DAY FROM (NOW() - rr.submitted_at)) AS age_in_days
    FROM regularization_requests rr
    JOIN approval_requests ar ON rr.approval_request_id = ar.id
    JOIN notifications n ON n.approval_request_id = ar.id
    WHERE rr.status = 'PENDING'
      AND n.is_actioned = true
),
age_ranges AS (
    SELECT
        CASE
            WHEN age_in_days <= 7 THEN '0-7 days'
            WHEN age_in_days <= 14 THEN '8-14 days'
            WHEN age_in_days <= 30 THEN '15-30 days'
            WHEN age_in_days <= 60 THEN '31-60 days'
            ELSE '60+ days'
        END AS age_range,
        CASE
            WHEN age_in_days <= 7 THEN 1
            WHEN age_in_days <= 14 THEN 2
            WHEN age_in_days <= 30 THEN 3
            WHEN age_in_days <= 60 THEN 4
            ELSE 5
        END AS sort_order
    FROM age_data
)
SELECT
    age_range,
    COUNT(*) AS count
FROM age_ranges
GROUP BY age_range, sort_order
ORDER BY sort_order;

\echo ''
\echo ''

-- =====================================================================================================================
-- 7. OPTIONAL: Export to CSV (Uncomment to use)
-- =====================================================================================================================
-- To export results to CSV file, uncomment the following command:
--
-- \copy (SELECT rr.id, rr.regularization_date, rr.reason_code, emp.employee_id, emp.first_name || ' ' || emp.last_name AS employee_name, emp.email AS employee_email, mgr.employee_id AS manager_code, mgr.first_name || ' ' || mgr.last_name AS manager_name, mgr.email AS manager_email, ar.id AS approval_request_id, n.id AS notification_id, n.actioned_at FROM regularization_requests rr JOIN approval_requests ar ON rr.approval_request_id = ar.id JOIN notifications n ON n.approval_request_id = ar.id JOIN employees emp ON rr.employee_id = emp.id JOIN employees mgr ON rr.approver_id = mgr.id WHERE rr.status = 'PENDING' AND n.is_actioned = true ORDER BY rr.submitted_at DESC) TO '/tmp/regularization_discrepancies.csv' WITH CSV HEADER;

\echo ''
\echo '===================================================================================================='
\echo 'END OF REPORT'
\echo '===================================================================================================='
\echo ''
\echo 'NOTE: These discrepancies indicate that managers have actioned notifications in their inbox,'
\echo '      but the regularization request status was not synchronized from PENDING to APPROVED/REJECTED.'
\echo ''
\echo 'RECOMMENDATION: Review the notification action handler logic to ensure proper status synchronization.'
\echo ''
