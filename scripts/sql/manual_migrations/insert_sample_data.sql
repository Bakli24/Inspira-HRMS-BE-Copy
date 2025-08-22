-- Insert sample workflow definitions
INSERT INTO workflow_definitions (
    id, name, workflow_type, description, version, 
    max_approval_days, requires_hr_approval, allow_self_approval, 
    approval_chain, is_active, created_at, updated_at
) VALUES 
(
    gen_random_uuid(),
    'Comp-Off Redemption Approval',
    'COMP_OFF_REDEMPTION',
    'Standard comp-off redemption approval process',
    '1.0',
    7,
    true,
    false,
    '{"chain": [{"level": 1, "name": "Manager Approval", "approver_type": "MANAGER", "required": true, "can_delegate": true, "due_days": 3}, {"level": 2, "name": "HR Approval", "approver_type": "HR", "required": true, "can_delegate": false, "due_days": 2}]}',
    true,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
),
(
    gen_random_uuid(),
    'Leave Request Approval',
    'LEAVE_REQUEST',
    'Standard leave request approval process',
    '1.0',
    5,
    false,
    false,
    '{"chain": [{"level": 1, "name": "Manager Approval", "approver_type": "MANAGER", "required": true, "can_delegate": true, "due_days": 3}]}',
    true,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
);

-- Insert sample workflow instances (using first employee and workflow definitions)
INSERT INTO workflow_instances (
    id, workflow_definition_id, requester_id, title, status,
    priority, current_level, data, created_at, submitted_at, updated_at
)
SELECT 
    gen_random_uuid(),
    wd.id,
    e.id,
    'Comp-off for weekend work on Jan 15, 2025',
    'IN_PROGRESS',
    'NORMAL',
    1,
    '{"comp_off_date": "2025-01-15", "work_date": "2025-01-12", "reason": "Weekend project deployment", "hours_worked": 8}',
    CURRENT_TIMESTAMP - INTERVAL '2 days',
    CURRENT_TIMESTAMP - INTERVAL '2 days',
    CURRENT_TIMESTAMP
FROM workflow_definitions wd, employees e
WHERE wd.workflow_type = 'COMP_OFF_REDEMPTION' 
  AND wd.name = 'Comp-Off Redemption Approval'
LIMIT 1;

INSERT INTO workflow_instances (
    id, workflow_definition_id, requester_id, title, status,
    priority, current_level, data, created_at, submitted_at, completed_at, updated_at
)
SELECT 
    gen_random_uuid(),
    wd.id,
    e.id,
    'Personal Leave - Jan 20-22, 2025',
    'APPROVED',
    'NORMAL',
    1,
    '{"leave_type": "PERSONAL", "start_date": "2025-01-20", "end_date": "2025-01-22", "reason": "Personal work", "days_requested": 3}',
    CURRENT_TIMESTAMP - INTERVAL '5 days',
    CURRENT_TIMESTAMP - INTERVAL '5 days',
    CURRENT_TIMESTAMP - INTERVAL '3 days',
    CURRENT_TIMESTAMP
FROM workflow_definitions wd, employees e
WHERE wd.workflow_type = 'LEAVE_REQUEST' 
  AND wd.name = 'Leave Request Approval'
LIMIT 1;