# Manager Reassignment Feature

## Overview

This feature automatically reassigns pending approval transactions (regularization, comp-off, leave applications) from an exited/changed reporting manager to the newly mapped manager.

## Problem Statement

When an employee's reporting manager changes (e.g., manager exits the company, organizational restructure), all their pending approval requests remain stuck with the old manager who may no longer have access to the system or authority to approve. This creates workflow bottlenecks and requires manual intervention by HR.

## Solution

The system now automatically detects manager changes during Oracle sync and reassigns all pending transactions to the new manager. **If the L1 manager exits without a replacement, the system automatically escalates to the L2 manager (skip-level manager) as a fallback.**

---

## Components

### 1. Manager Reassignment Service
**File:** `src/services/manager_reassignment_service.py`

Core service that handles the reassignment logic.

**Key Methods:**
- `reassign_pending_transactions()` - Reassigns all pending transactions for a single employee
- `handle_bulk_manager_changes()` - Handles multiple manager changes in bulk (used by Oracle sync)
- `get_pending_transaction_counts()` - Gets counts of pending transactions for auditing

**Supported Transaction Types:**
- ✅ Regularization requests (`RegularizationRequest`)
- ✅ Comp-off credit requests (`CompoffCreditRequest`)
- ✅ Comp-off avail/redemption requests (`CompoffAvailRequest`)
- ✅ Leave applications (`LeaveApplication`)
- ✅ Pending notifications (`Notification`)
- ✅ Approval workflow requests (`ApprovalRequest`)

### 2. Oracle Sync Integration
**File:** `scripts/oracle_dumps/08_update_employee_managers.py`

Modified to automatically trigger reassignment when manager changes are detected.

**Flow:**
1. Fetch current `manager_l1_id` before update
2. Update employee's manager from Oracle data
3. Detect if `manager_l1_id` changed
4. Track all manager changes in a list
5. After commit, call `ManagerReassignmentService.handle_bulk_manager_changes()`
6. **L2 Fallback:** If `new_manager_id` is null, automatically use `manager_l2_id`
7. Log reassignment results (with fallback indicator if used)

**Example Output:**
```
Successfully updated 150 employee manager records in the database.
Processing pending transaction reassignments for 12 employees with manager changes...
Employee abc-123-def: Reassigned 5 pending transactions (Regularization: 2, CompOff Credit: 1, Leave: 2)
Employee xyz-456-ghi: Reassigned 3 pending transactions [L2 FALLBACK USED] (Regularization: 1, CompOff Avail: 2)
Successfully reassigned 23 total pending transactions across all employees.
```

**Note:** The `[L2 FALLBACK USED]` indicator appears when an employee's L1 manager is null and transactions are escalated to their L2 manager.

### 3. API Endpoints
**File:** `src/api/employees.py`

Two new endpoints for manual management:

#### POST `/api/v1/employees/{employee_id}/reassign-pending-transactions`
Manually trigger reassignment of all pending transactions to the employee's current manager.

**Authorization:** Requires `HR_MANAGER` or `ADMIN` role

**Use Cases:**
- Fixing historical data where manager changes weren't synced
- Immediately reassigning after a manual manager update
- Testing the reassignment functionality

**Example Request:**
```bash
POST /api/v1/employees/abc-123-def-456/reassign-pending-transactions
Authorization: Bearer <token>
```

**Example Response (Normal):**
```json
{
  "success": true,
  "employee_id": "abc-123-def-456",
  "new_manager_id": "xyz-789-ghi-012",
  "total_reassigned": 5,
  "fallback_to_l2": false,
  "details": {
    "regularization": 2,
    "compoff_credit": 1,
    "compoff_avail": 0,
    "leave": 2,
    "notifications": 0,
    "approvals": 0
  },
  "message": "Successfully reassigned 5 pending transactions to current manager"
}
```

**Example Response (L2 Fallback Used):**
```json
{
  "success": true,
  "employee_id": "abc-123-def-456",
  "new_manager_id": "lmn-456-opq-789",
  "total_reassigned": 5,
  "fallback_to_l2": true,
  "details": {
    "regularization": 2,
    "compoff_credit": 1,
    "compoff_avail": 0,
    "leave": 2,
    "notifications": 0,
    "approvals": 0
  },
  "message": "Successfully reassigned 5 pending transactions to L2 manager (L1 manager not available)"
}
```

#### GET `/api/v1/employees/{employee_id}/pending-transactions-summary`
Get a summary of pending transactions for an employee.

**Authorization:**
- Employee can view their own
- Manager can view their direct reports
- HR/Admin can view all

**Example Response:**
```json
{
  "employee_id": "abc-123-def-456",
  "employee_name": "John Doe",
  "current_manager_id": "xyz-789-ghi-012",
  "current_manager_name": "Jane Smith",
  "total_pending": 5,
  "breakdown": {
    "regularization": 2,
    "compoff_credit": 1,
    "compoff_avail": 0,
    "leave": 2
  }
}
```

---

## How It Works

### Automatic Reassignment (Oracle Sync)

```
┌─────────────────────┐
│  Oracle HCM API     │
│  (Manager Data)     │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Fetch Current      │
│  manager_l1_id      │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Update Employee    │
│  with New Manager   │
└──────────┬──────────┘
           │
           ▼
    ┌──────────────┐
    │ Manager      │───Yes───┐
    │ Changed?     │         │
    └──────┬───────┘         │
           │                 ▼
           No      ┌──────────────────────┐
           │       │  Track Change:       │
           │       │  - employee_id       │
           │       │  - old_manager_id    │
           │       │  - new_manager_id    │
           │       └──────────┬───────────┘
           │                  │
           ▼                  ▼
    ┌──────────────┐   ┌─────────────────────┐
    │  Skip        │   │  Reassign Service   │
    │  Reassignment│   │  + L2 Fallback      │
    └──────────────┘   └──────────┬──────────┘
                                  │
                                  ▼
                         ┌────────────────┐
                         │ new_manager_id │───Yes───┐
                         │ is null?       │         │
                         └────────┬───────┘         │
                                  │                 ▼
                                  No     ┌──────────────────┐
                                  │      │ Use manager_l2_id│
                                  │      │ as Fallback      │
                                  │      └─────────┬────────┘
                                  │                │
                                  ▼                ▼
                       ┌──────────────────────────────┐
                       │  Reassign Transactions:      │
                       │  - Regularization            │
                       │  - CompOff Credit/Avail      │
                       │  - Leave                     │
                       │  - Notifications             │
                       │  - Approvals                 │
                       └──────────┬───────────────────┘
                                  │
                                  ▼
                       ┌─────────────────────┐
                       │  Log Results        │
                       │  [L2 FALLBACK USED] │
                       │  Commit Changes     │
                       └─────────────────────┘
```

### L2 Manager Fallback Logic

When an employee's L1 manager exits without a replacement (`manager_l1_id` becomes `null`), the system automatically escalates to the L2 manager (skip-level manager):

```
IF new_manager_id is NULL:
    ↓
    Fetch employee.manager_l2_id
    ↓
    IF manager_l2_id exists:
        ↓
        new_manager_id = manager_l2_id
        fallback_used = TRUE
        ↓
        Proceed with reassignment to L2
    ELSE:
        ↓
        Skip reassignment (no manager available)
```

**Benefits:**
- ✅ Prevents transactions from being stuck when L1 manager exits
- ✅ Automatic escalation to skip-level manager
- ✅ No manual HR intervention needed
- ✅ Clear logging shows when L2 fallback was used

### Manual Reassignment (API Endpoint)

```
┌─────────────────────┐
│  HR/Admin User      │
│  Makes API Call     │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Verify Employee    │
│  Exists & Has       │
│  Manager            │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Find All Pending   │
│  Transactions for   │
│  Employee           │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Update approver_id │
│  to Current Manager │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Return Summary     │
│  of Reassignments   │
└─────────────────────┘
```

---

## Database Changes

### Tables Affected

1. **regularization_requests**
   - `approver_id` updated to new manager
   - `updated_at` timestamp updated

2. **compoff_credit_requests**
   - `approver_id` updated to new manager
   - `updated_at` timestamp updated

3. **compoff_avail_requests**
   - `approver_id` updated to new manager
   - `updated_at` timestamp updated

4. **leave_applications**
   - Only `updated_at` timestamp updated
   - Leave approval uses `employee.manager_l1_id` dynamically, so no `approver_id` field

5. **notifications**
   - `recipient_id` updated from old manager to new manager (for unread ACTION notifications)
   - `updated_at` timestamp updated

6. **approval_requests**
   - `current_approver_id` updated to new manager
   - `updated_at` timestamp updated

---

## Safety Features

### 1. Only Pending Transactions
Reassignment only affects transactions with `status = PENDING`. Approved, rejected, or cancelled transactions are never touched.

### 2. Change Detection
System only processes reassignment if `old_manager_id != new_manager_id`. No unnecessary updates.

### 3. New Manager Required
Reassignment only happens if `new_manager_id` is not null. If an employee's manager is removed (set to null), pending transactions remain unchanged.

### 4. Old Manager Filtering
For safety, when `old_manager_id` is known, the update queries also filter by it:
```sql
WHERE employee_id = ?
  AND approver_id = old_manager_id  -- Safety check
  AND status = 'PENDING'
```

### 5. Transaction Logging
All reassignments are logged with:
- Employee ID
- Old manager ID → New manager ID
- Count of each transaction type reassigned
- Total reassignments

### 6. Error Handling
If reassignment fails, Oracle sync still succeeds. Manager updates are committed first, then reassignment is attempted separately. This prevents data corruption.

---

## Testing

### Test Scenarios

#### 1. **Oracle Sync - Manager Change**
```bash
# Run Oracle manager sync script
python scripts/oracle_dumps/08_update_employee_managers.py

# Expected: Automatic reassignment logged in console
```

#### 2. **Manual Reassignment - API**
```bash
# Get pending transactions summary
curl -X GET "http://localhost:8000/api/v1/employees/{employee_id}/pending-transactions-summary" \
  -H "Authorization: Bearer <hr_token>"

# Trigger manual reassignment
curl -X POST "http://localhost:8000/api/v1/employees/{employee_id}/reassign-pending-transactions" \
  -H "Authorization: Bearer <hr_token>"
```

#### 3. **Verify Reassignment**
```sql
-- Check regularization requests were reassigned
SELECT employee_id, approver_id, status, updated_at
FROM regularization_requests
WHERE employee_id = '<employee_uuid>'
  AND status = 'PENDING';

-- Check comp-off requests were reassigned
SELECT employee_id, approver_id, status, updated_at
FROM compoff_credit_requests
WHERE employee_id = '<employee_uuid>'
  AND status = 'PENDING';
```

### Edge Cases Tested

✅ Employee has no manager (null) → No reassignment (safe fail)
✅ Employee manager changes to same manager → No reassignment (optimization)
✅ Employee has no pending transactions → No database updates
✅ Only regularization pending, no leaves → Only regularization updated
✅ Old manager ID unknown (first assignment) → All pending transactions reassigned to new manager

---

## Monitoring & Troubleshooting

### Logs to Monitor

**Oracle Sync:**
```
INFO - Manager L1 changed for employee 12345: old-uuid-123 -> new-uuid-456
INFO - Employee abc-def-ghi: Reassigned 5 pending transactions (Regularization: 2, ...)
INFO - Successfully reassigned 23 total pending transactions across all employees.
```

**API Endpoint:**
```
INFO - Manual reassignment triggered for employee abc-def-ghi by user xyz-123
INFO - Reassigned 5 pending transactions to manager new-uuid-456
```

### Common Issues

**Issue:** "Employee has no manager assigned. Cannot reassign transactions."
- **Cause:** Employee's `manager_l1_id` is null
- **Solution:** Assign a manager to the employee first, then retry reassignment

**Issue:** Reassignment count is 0 but employee has pending approvals
- **Cause:** Approver already matches current manager OR status is not PENDING
- **Solution:** Verify `approver_id` field and `status` in affected tables

**Issue:** Oracle sync completes but no reassignments logged
- **Cause:** No manager changes detected in the sync data
- **Solution:** Verify Oracle API is returning updated manager data

---

## Future Enhancements

### Potential Improvements

1. **Notification to New Manager**
   - Send email/in-app notification to new manager about inherited pending approvals
   - Include summary of how many requests transferred to them

2. **Notification to Employee**
   - Inform employee that their pending requests now have a new approver
   - Reduce confusion when approval comes from unexpected person

3. **Audit Trail**
   - Create dedicated `manager_change_audit` table
   - Track: employee, old_manager, new_manager, change_date, reassignment_counts
   - Useful for compliance and reporting

4. **Batch Notification Cleanup**
   - Not just reassign notifications, but also archive/mark old ones as obsolete
   - Prevent old manager from seeing stale notifications after exit

5. **Escalation Logic**
   - If new manager is also exited, escalate to `manager_l2_id`
   - Configurable escalation rules

6. **Dashboard Widget**
   - HR dashboard showing recent manager changes and reassignments
   - Alert if any employee has > 10 pending transactions during manager change

---

## API Reference

### Reassign Pending Transactions

**Endpoint:** `POST /api/v1/employees/{employee_id}/reassign-pending-transactions`

**Headers:**
- `Authorization: Bearer <token>` (Required: HR_MANAGER or ADMIN role)

**Path Parameters:**
- `employee_id` (UUID) - The employee whose pending transactions should be reassigned

**Response:** 200 OK
```json
{
  "success": true,
  "employee_id": "string (UUID)",
  "new_manager_id": "string (UUID)",
  "total_reassigned": "integer",
  "details": {
    "regularization": "integer",
    "compoff_credit": "integer",
    "compoff_avail": "integer",
    "leave": "integer",
    "notifications": "integer",
    "approvals": "integer"
  },
  "message": "string"
}
```

**Error Responses:**
- `400` - Employee has no manager assigned
- `403` - Insufficient permissions (not HR_MANAGER or ADMIN)
- `404` - Employee not found

---

### Get Pending Transactions Summary

**Endpoint:** `GET /api/v1/employees/{employee_id}/pending-transactions-summary`

**Headers:**
- `Authorization: Bearer <token>` (Employee, Manager, HR, or Admin)

**Path Parameters:**
- `employee_id` (UUID) - The employee whose pending transactions to view

**Response:** 200 OK
```json
{
  "employee_id": "string (UUID)",
  "employee_name": "string",
  "current_manager_id": "string (UUID) | null",
  "current_manager_name": "string | null",
  "total_pending": "integer",
  "breakdown": {
    "regularization": "integer",
    "compoff_credit": "integer",
    "compoff_avail": "integer",
    "leave": "integer"
  }
}
```

**Error Responses:**
- `403` - Insufficient permissions (not self, manager, HR, or admin)
- `404` - Employee not found

---

## Configuration

### Environment Variables

No new environment variables required. The feature uses existing database connections and Oracle API credentials.

### Constants

**In `ManagerReassignmentService`:**
- All pending transactions are reassigned automatically
- No configurable thresholds or limits

**In Oracle Sync Script:**
- Reassignment happens after successful manager update commit
- Errors in reassignment don't rollback manager updates

---

## Security Considerations

1. **Authorization:** Only HR_MANAGER and ADMIN roles can manually trigger reassignment
2. **Audit Trail:** All reassignments are logged with timestamp and user info
3. **Data Integrity:** Only pending transactions are affected; approved/rejected data never changes
4. **Transaction Safety:** Manager updates and reassignments are in separate commits
5. **Permission Checks:** API endpoints verify user has permission to view/modify data

---

## Conclusion

This feature eliminates the manual overhead of reassigning pending approvals when managers change, ensuring smooth workflow continuity and reducing HR administrative burden. The automatic Oracle sync integration means the system stays up-to-date with organizational changes without manual intervention.

For questions or issues, contact the development team or check the logs for detailed reassignment information.
