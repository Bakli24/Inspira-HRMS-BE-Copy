# Notification System API Specification

## Overview

The notification system provides comprehensive support for workflow-based notifications with two main types:

1. **Action Notifications** - Require user action (e.g., submit regularization, approve requests)
2. **Read Notifications** - Informational updates (e.g., request approved/rejected)

The system focuses on attendance regularization workflow with predefined reasons and manager approval flow.

## Base URL

```
https://your-domain.com/api/v1/notifications
```

## Authentication

All endpoints require Bearer token authentication:

```
Authorization: Bearer <access_token>
```

## Error Responses

All endpoints follow standard HTTP status codes:

- `200` - Success
- `400` - Bad Request (validation errors)
- `401` - Unauthorized (invalid/missing token)
- `403` - Forbidden (insufficient permissions)
- `404` - Not Found
- `422` - Unprocessable Entity (validation errors)
- `500` - Internal Server Error

Error response format:
```json
{
    "detail": "Error message",
    "status_code": 400
}
```

## Data Models

### NotificationType
```typescript
enum NotificationType {
    ACTION = "ACTION",  // Requires user action
    READ = "READ"       // Information/status update
}
```

### NotificationCategory
```typescript
enum NotificationCategory {
    ATTENDANCE_REGULARIZATION = "ATTENDANCE_REGULARIZATION",
    COMP_OFF = "COMP_OFF",
    LEAVE_APPLICATION = "LEAVE_APPLICATION",
    PERFORMANCE_EVALUATION = "PERFORMANCE_EVALUATION",
    REIMBURSEMENT = "REIMBURSEMENT",
    SYSTEM = "SYSTEM",
    HR_ANNOUNCEMENT = "HR_ANNOUNCEMENT"
}
```

### NotificationPriority
```typescript
enum NotificationPriority {
    LOW = "LOW",
    NORMAL = "NORMAL",
    HIGH = "HIGH",
    URGENT = "URGENT"
}
```

### RegularizationReason
```typescript
enum RegularizationReason {
    PERSONAL_EMERGENCY = "PERSONAL_EMERGENCY",
    PLANNED_LEAVE = "PLANNED_LEAVE",
    CHANGE_IN_SHIFT = "CHANGE_IN_SHIFT",
    FORGOT_PUNCH_IN = "FORGOT_PUNCH_IN",
    FORGOT_PUNCH_OUT = "FORGOT_PUNCH_OUT",
    BUSINESS_TRAVEL = "BUSINESS_TRAVEL"
}
```

### Notification
```typescript
interface Notification {
    id: string;
    notification_type: NotificationType;
    category: NotificationCategory;
    priority: NotificationPriority;
    title: string;
    message: string;
    action_text?: string;        // Button text for ACTION notifications
    action_url?: string;         // Deep link for ACTION notifications
    is_read: boolean;
    is_actioned: boolean;        // For ACTION notifications
    read_at?: string;           // ISO datetime
    actioned_at?: string;       // ISO datetime
    expires_at?: string;        // ISO datetime
    metadata?: Record<string, any>;
    tags?: string[];
    created_at: string;         // ISO datetime
    workflow_instance_id?: string;
    reference_type?: string;
    reference_id?: string;
    sender_id?: string;
}
```

### MissingPunch
```typescript
interface MissingPunch {
    date: string;               // ISO date (YYYY-MM-DD)
    punch_record_id: string;
    missing_types: string[];    // ["PUNCH_IN", "PUNCH_OUT"]
    existing_punch_in?: string; // ISO datetime
    existing_punch_out?: string; // ISO datetime
}
```

### AttendanceRegularizationRequest
```typescript
interface AttendanceRegularizationRequest {
    punch_date: string;                    // ISO date (YYYY-MM-DD)
    reason: RegularizationReason;
    missing_punch_type: string;           // "PUNCH_IN", "PUNCH_OUT", or "BOTH"
    requested_punch_in?: string;          // ISO datetime
    requested_punch_out?: string;         // ISO datetime
    description?: string;
    supporting_documents?: string[];       // URLs to uploaded documents
}
```

### AttendanceRegularizationResponse
```typescript
interface AttendanceRegularizationResponse {
    id: string;
    employee_id: string;
    punch_date: string;                   // ISO date
    reason: RegularizationReason;
    reason_display: string;               // Human-readable reason
    missing_punch_type: string;
    requested_punch_in?: string;          // ISO datetime
    requested_punch_out?: string;         // ISO datetime
    description?: string;
    supporting_documents?: string[];
    status: string;                       // "DRAFT", "SUBMITTED", "APPROVED", "REJECTED"
    manager_id?: string;
    manager_comments?: string;
    approved_punch_in?: string;           // ISO datetime
    approved_punch_out?: string;          // ISO datetime
    punch_record_id?: string;
    created_at: string;                   // ISO datetime
    updated_at: string;                   // ISO datetime
    submitted_at?: string;                // ISO datetime
    processed_at?: string;                // ISO datetime
}
```

## API Endpoints

### 1. Get All Notifications

**Endpoint:** `GET /notifications/`

**Description:** Get notifications for the authenticated user with filtering options.

**Query Parameters:**
- `notification_type` (optional): Filter by type (ACTION/READ)
- `category` (optional): Filter by category
- `unread_only` (optional): Boolean, show only unread notifications
- `limit` (optional): Max results (default 50, max 100)
- `offset` (optional): Skip results (default 0)

**Response:** `200 OK`
```json
[
    {
        "id": "uuid",
        "notification_type": "ACTION",
        "category": "ATTENDANCE_REGULARIZATION",
        "priority": "HIGH",
        "title": "Attendance Regularization Required",
        "message": "You have 2 incomplete attendance record(s) that need regularization.",
        "action_text": "Regularize Attendance",
        "action_url": "/employee/attendance/regularize",
        "is_read": false,
        "is_actioned": false,
        "expires_at": "2024-01-22T10:00:00Z",
        "metadata": {
            "missing_punches": [...],
            "total_count": 2,
            "action_type": "REGULARIZE_ATTENDANCE"
        },
        "tags": ["attendance", "action_required"],
        "created_at": "2024-01-15T10:00:00Z"
    }
]
```

### 2. Get Action Notifications

**Endpoint:** `GET /notifications/actions`

**Description:** Get pending action notifications that require user intervention.

**Response:** `200 OK`
```json
[
    {
        "id": "uuid",
        "notification_type": "ACTION",
        "category": "ATTENDANCE_REGULARIZATION",
        "priority": "HIGH",
        "title": "Attendance Regularization Required",
        "message": "Submit regularization for missing punch on Jan 15, 2024",
        "action_text": "Submit Request",
        "action_url": "/employee/attendance/regularize",
        "is_read": false,
        "is_actioned": false,
        "created_at": "2024-01-15T10:00:00Z"
    }
]
```

### 3. Get Notification Counts

**Endpoint:** `GET /notifications/counts`

**Description:** Get notification counts for badge display.

**Response:** `200 OK`
```json
{
    "total_unread": 5,
    "pending_actions": 2
}
```

### 4. Mark Notification as Read

**Endpoint:** `PATCH /notifications/{notification_id}/read`

**Description:** Mark a specific notification as read.

**Response:** `200 OK`
```json
{
    "message": "Notification marked as read"
}
```

### 5. Mark Notification as Actioned

**Endpoint:** `PATCH /notifications/{notification_id}/actioned`

**Description:** Mark an action notification as completed.

**Response:** `200 OK`
```json
{
    "message": "Notification marked as actioned"
}
```

## Attendance Regularization Endpoints

### 6. Get Missing Punches

**Endpoint:** `GET /notifications/attendance/missing-punches`

**Description:** Get punch records that need regularization for current payroll month.

**Query Parameters:**
- `start_date` (optional): Start date for checking (YYYY-MM-DD)
- `end_date` (optional): End date for checking (YYYY-MM-DD)

**Response:** `200 OK`
```json
[
    {
        "date": "2024-01-15",
        "punch_record_id": "uuid",
        "missing_types": ["PUNCH_OUT"],
        "existing_punch_in": "2024-01-15T09:00:00Z",
        "existing_punch_out": null
    }
]
```

### 7. Create Regularization Alerts

**Endpoint:** `POST /notifications/attendance/regularization-alerts`

**Description:** Generate action notifications for missing punch regularization.

**Response:** `200 OK`
```json
{
    "message": "Created 1 regularization alert(s)",
    "notification_count": 1
}
```

### 8. Create Regularization Request

**Endpoint:** `POST /notifications/attendance/regularization`

**Description:** Submit an attendance regularization request.

**Request Body:**
```json
{
    "punch_date": "2024-01-15",
    "reason": "FORGOT_PUNCH_OUT",
    "missing_punch_type": "PUNCH_OUT",
    "requested_punch_out": "2024-01-15T18:00:00Z",
    "description": "Left office at 6 PM but forgot to punch out due to urgent client call",
    "supporting_documents": []
}
```

**Response:** `200 OK`
```json
{
    "id": "uuid",
    "employee_id": "uuid",
    "punch_date": "2024-01-15",
    "reason": "FORGOT_PUNCH_OUT",
    "reason_display": "Forgot to Punch Out",
    "missing_punch_type": "PUNCH_OUT",
    "requested_punch_out": "2024-01-15T18:00:00Z",
    "description": "Left office at 6 PM but forgot to punch out due to urgent client call",
    "status": "SUBMITTED",
    "manager_id": "uuid",
    "created_at": "2024-01-16T10:00:00Z",
    "submitted_at": "2024-01-16T10:00:00Z"
}
```

### 9. Get Regularization History

**Endpoint:** `GET /notifications/attendance/regularization`

**Description:** Get attendance regularization request history.

**Query Parameters:**
- `limit` (optional): Max results (default 20, max 100)

**Response:** `200 OK`
```json
[
    {
        "id": "uuid",
        "punch_date": "2024-01-15",
        "reason": "FORGOT_PUNCH_OUT",
        "reason_display": "Forgot to Punch Out",
        "status": "APPROVED",
        "manager_comments": "Approved as requested",
        "created_at": "2024-01-16T10:00:00Z",
        "processed_at": "2024-01-16T14:30:00Z"
    }
]
```

## Manager Approval Endpoints

### 10. Get Pending Regularizations (Manager)

**Endpoint:** `GET /notifications/manager/pending-regularizations`

**Description:** Get pending attendance regularization requests for manager approval.

**Response:** `200 OK`
```json
[
    {
        "id": "uuid",
        "employee_id": "uuid",
        "punch_date": "2024-01-15",
        "reason": "FORGOT_PUNCH_OUT",
        "reason_display": "Forgot to Punch Out",
        "requested_punch_out": "2024-01-15T18:00:00Z",
        "description": "Client meeting ran late",
        "status": "SUBMITTED",
        "created_at": "2024-01-16T10:00:00Z"
    }
]
```

### 11. Approve Regularization (Manager)

**Endpoint:** `POST /notifications/manager/regularization/{request_id}/approve`

**Description:** Approve an attendance regularization request.

**Request Body:**
```json
{
    "approved_punch_out": "2024-01-15T18:00:00Z",
    "comments": "Approved as requested. Valid business reason provided."
}
```

**Response:** `200 OK`
```json
{
    "message": "Regularization request approved successfully"
}
```

### 12. Reject Regularization (Manager)

**Endpoint:** `POST /notifications/manager/regularization/{request_id}/reject`

**Description:** Reject an attendance regularization request.

**Request Body:**
```json
{
    "comments": "Insufficient justification provided. Please provide more details."
}
```

**Response:** `200 OK`
```json
{
    "message": "Regularization request rejected"
}
```

### 13. Request Changes (Manager)

**Endpoint:** `POST /notifications/manager/regularization/{request_id}/request-changes`

**Description:** Request changes to a regularization request.

**Request Body:**
```json
{
    "comments": "Please adjust the punch out time to 5:30 PM as per office records."
}
```

**Response:** `200 OK`
```json
{
    "message": "Changes requested for regularization request"
}
```

## Frontend Implementation Guide

### 1. Notification Polling/Real-time Updates

**Option A: Polling**
```typescript
// Poll for new notifications every 30 seconds
const pollNotifications = async () => {
    try {
        const response = await fetch('/api/v1/notifications/counts');
        const counts = await response.json();
        updateBadgeCounts(counts);
    } catch (error) {
        console.error('Failed to fetch notification counts:', error);
    }
};

setInterval(pollNotifications, 30000);
```

**Option B: WebSocket (Future Enhancement)**
```typescript
// Connect to WebSocket for real-time notifications
const ws = new WebSocket('ws://your-domain/ws/notifications');
ws.onmessage = (event) => {
    const notification = JSON.parse(event.data);
    displayNotification(notification);
    updateBadgeCounts();
};
```

### 2. Notification Badge Component

```typescript
interface NotificationBadgeProps {
    count: number;
    type: 'total' | 'actions';
}

const NotificationBadge: React.FC<NotificationBadgeProps> = ({ count, type }) => {
    return (
        <div className={`notification-badge ${type === 'actions' ? 'urgent' : ''}`}>
            {count > 99 ? '99+' : count}
        </div>
    );
};
```

### 3. Action Notification Handler

```typescript
const handleActionNotification = async (notification: Notification) => {
    if (notification.action_url) {
        // Navigate to action URL
        window.location.href = notification.action_url;
    }
    
    // Mark as actioned after user completes action
    await fetch(`/api/v1/notifications/${notification.id}/actioned`, {
        method: 'PATCH',
        headers: { 'Authorization': `Bearer ${token}` }
    });
};
```

### 4. Regularization Flow Implementation

```typescript
// Step 1: Check for missing punches
const checkMissingPunches = async () => {
    const response = await fetch('/api/v1/notifications/attendance/missing-punches');
    const missingPunches = await response.json();
    
    if (missingPunches.length > 0) {
        // Show regularization form
        showRegularizationModal(missingPunches);
    }
};

// Step 2: Submit regularization request
const submitRegularization = async (data: AttendanceRegularizationRequest) => {
    const response = await fetch('/api/v1/notifications/attendance/regularization', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify(data)
    });
    
    if (response.ok) {
        showSuccessMessage('Regularization request submitted successfully');
        refreshNotifications();
    }
};

// Step 3: Manager approval interface
const ManagerApprovalComponent = () => {
    const [pendingRequests, setPendingRequests] = useState([]);
    
    useEffect(() => {
        fetchPendingRequests();
    }, []);
    
    const handleApprove = async (requestId: string, approvalData: any) => {
        await fetch(`/api/v1/notifications/manager/regularization/${requestId}/approve`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify(approvalData)
        });
        
        fetchPendingRequests(); // Refresh list
    };
};
```

### 5. Notification List Component

```typescript
const NotificationList: React.FC = () => {
    const [notifications, setNotifications] = useState<Notification[]>([]);
    const [filter, setFilter] = useState<'all' | 'actions' | 'read'>('all');
    
    useEffect(() => {
        fetchNotifications();
    }, [filter]);
    
    const fetchNotifications = async () => {
        const params = new URLSearchParams();
        if (filter === 'actions') params.set('notification_type', 'ACTION');
        if (filter === 'read') params.set('notification_type', 'READ');
        
        const response = await fetch(`/api/v1/notifications/?${params}`);
        const data = await response.json();
        setNotifications(data);
    };
    
    const markAsRead = async (notificationId: string) => {
        await fetch(`/api/v1/notifications/${notificationId}/read`, {
            method: 'PATCH',
            headers: { 'Authorization': `Bearer ${token}` }
        });
        
        // Update local state
        setNotifications(prev => 
            prev.map(n => n.id === notificationId ? { ...n, is_read: true } : n)
        );
    };
    
    return (
        <div className="notification-list">
            {notifications.map(notification => (
                <NotificationItem 
                    key={notification.id} 
                    notification={notification} 
                    onMarkRead={markAsRead}
                    onAction={handleActionNotification}
                />
            ))}
        </div>
    );
};
```

### 6. Error Handling

```typescript
const apiCall = async (url: string, options: RequestInit) => {
    try {
        const response = await fetch(url, {
            ...options,
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json',
                ...options.headers
            }
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Request failed');
        }
        
        return await response.json();
    } catch (error) {
        console.error('API call failed:', error);
        showErrorMessage(error.message);
        throw error;
    }
};
```

## Notification Workflow Examples

### Employee Attendance Regularization Flow

1. **Missing Punch Detection**
   - System detects missing punch out for Jan 15, 2024
   - Creates ACTION notification for employee

2. **Employee Submits Request**
   - Employee sees notification: "Attendance Regularization Required"
   - Clicks "Regularize Attendance" button
   - Fills form with reason "FORGOT_PUNCH_OUT" and time "18:00"
   - Submits request

3. **Manager Receives Notification**
   - Manager gets ACTION notification: "Attendance Regularization Approval Required"
   - Manager reviews request and employee justification
   - Manager approves with comments

4. **Completion Notifications**
   - Employee gets READ notification: "Regularization Request Approved"
   - Manager gets READ notification: "Regularization Request Approved"
   - Punch record updated automatically

### Manager Approval Actions

1. **Approve**: Accept request as submitted
2. **Reject**: Decline request with mandatory comments
3. **Request Changes**: Send back to employee for modifications

## Security Considerations

- All endpoints require authentication
- Managers can only approve requests from their direct reports
- Sensitive data is not exposed in notification metadata
- Rate limiting should be implemented for notification endpoints
- Input validation on all request bodies

## Performance Optimization

- Use pagination for notification lists
- Implement caching for frequently accessed data
- Consider WebSocket for real-time updates in production
- Batch notification operations where possible
- Use database indexes for efficient querying

This specification provides a complete foundation for implementing the notification system frontend with comprehensive attendance regularization workflow support.