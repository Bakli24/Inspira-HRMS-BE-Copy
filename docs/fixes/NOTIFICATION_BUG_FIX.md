# Roster Notification Bug Fix

## 🐛 **Issue Identified**
From the debug log, the error was:
```
AttributeError: type object 'RosterEntry' has no attribute 'submission_id'
```

## 🔍 **Root Cause**
The `RosterNotificationService` was using the wrong column name in database queries:
- **Incorrect**: `RosterEntry.submission_id` ❌
- **Correct**: `RosterEntry.roster_submission_id` ✅

## ✅ **Fix Applied**
Updated 3 database queries in `/src/services/roster_notification_service.py`:

### 1. Main Employee Query (line 236):
```python
# BEFORE (BROKEN)
.where(RosterEntry.submission_id == submission_id)

# AFTER (FIXED)
.where(RosterEntry.roster_submission_id == submission_id)
```

### 2. Count Query (line 250):
```python
# BEFORE (BROKEN)  
.where(RosterEntry.submission_id == submission_id)

# AFTER (FIXED)
.where(RosterEntry.roster_submission_id == submission_id)
```

### 3. Debug Query (line 258):
```python
# BEFORE (BROKEN)
.where(RosterEntry.submission_id == submission_id)

# AFTER (FIXED)
.where(RosterEntry.roster_submission_id == submission_id)
```

## 🎯 **Expected Result After Fix**
When you submit a roster now, the debug logs should show:
```
📧 Step A: Found [N] affected employees:
📧   1. John Doe (ID: [uuid])
📧   2. Jane Smith (ID: [uuid])
...
📧 Final result: [N] notifications sent successfully
```

Instead of:
```
📧 ⚠️ WARNING: No affected employees found - no notifications will be sent!
```

## 🧪 **Testing**
1. **Restart the server** (if needed)
2. **Submit a roster** through the frontend
3. **Check debug logs** for notification success messages
4. **Verify in database**: Check `notifications` table for new entries

The notifications should now be successfully created for all employees affected by the roster submission!