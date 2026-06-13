# Parent-Student Linking API Documentation

## Overview

This API provides endpoints for parent-student account linking functionality with client-side validation, optimistic UI updates, and polling fallback mechanisms.

## Base URL

All endpoints are prefixed with `/accounts/api/parent-link/`

## Authentication

All endpoints require authentication. Users must be logged in and have the appropriate role (parent or student).

## Endpoints

### 1. Validate Student Username

Validates if a student username exists and is available for linking.

**Endpoint:** `GET /accounts/api/parent-link/validate/`

**Query Parameters:**
- `username` (string, required): The username to validate

**Response:**
```json
{
    "valid": bool,
    "exists": bool,
    "is_student": bool,
    "already_linked": bool,
    "has_pending_request": bool,
    "message": "Validation message"
}
```

**Example Request:**
```javascript
GET /accounts/api/parent-link/validate/?username=student11
```

**Example Response (Valid):**
```json
{
    "valid": true,
    "exists": true,
    "is_student": true,
    "already_linked": false,
    "has_pending_request": false,
    "message": "✓ Username 'student11' is valid and available."
}
```

**Example Response (Already Linked):**
```json
{
    "valid": false,
    "exists": true,
    "is_student": true,
    "already_linked": true,
    "has_pending_request": false,
    "message": "You are already linked with student11."
}
```

**Error Response (403):**
```json
{
    "error": "Only parents can validate student usernames."
}
```

---

### 2. Send Link Request

Creates a new parent-student link request.

**Endpoint:** `POST /accounts/api/parent-link/request/`

**Request Body:**
```json
{
    "student_username": "string (required)",
    "message": "string (optional)"
}
```

**Response (Success - 201):**
```json
{
    "success": true,
    "request_id": 123,
    "message": "Link request sent to student11! The student will receive a notification.",
    "request": {
        "id": 123,
        "student_username": "student11",
        "message": "Optional message",
        "status": "pending",
        "requested_at": "2025-11-16T12:00:00Z"
    }
}
```

**Response (Error - 400):**
```json
{
    "success": false,
    "error": "Student username is required."
}
```

**Response (Error - 404):**
```json
{
    "success": false,
    "error": "No student account found with username 'student11'."
}
```

**Example Request:**
```javascript
POST /accounts/api/parent-link/request/
Content-Type: application/json
{
    "student_username": "student11",
    "message": "Hello, please accept my link request!"
}
```

---

### 3. Get Pending Link Requests

Gets all pending link requests for the current user.

**Endpoint:** `GET /accounts/api/parent-link/requests/`

**Response:**
```json
{
    "requests": [
        {
            "id": 123,
            "parent_username": "parent1",
            "student_username": "student11",
            "message": "Optional message",
            "status": "pending",
            "requested_at": "2025-11-16T12:00:00Z"
        }
    ],
    "count": 1
}
```

**Note:** 
- For students: Returns requests sent to them
- For parents: Returns requests they sent

**Example Request:**
```javascript
GET /accounts/api/parent-link/requests/
```

---

### 4. Check Link Request Status

Gets the status of a specific link request.

**Endpoint:** `GET /accounts/api/parent-link/status/<request_id>/`

**Path Parameters:**
- `request_id` (integer, required): The ID of the request

**Response (Success):**
```json
{
    "id": 123,
    "status": "pending",
    "parent_username": "parent1",
    "student_username": "student11",
    "requested_at": "2025-11-16T12:00:00Z",
    "responded_at": null
}
```

**Response (Accepted):**
```json
{
    "id": 123,
    "status": "accepted",
    "parent_username": "parent1",
    "student_username": "student11",
    "requested_at": "2025-11-16T12:00:00Z",
    "responded_at": "2025-11-16T12:05:00Z"
}
```

**Example Request:**
```javascript
GET /accounts/api/parent-link/status/123/
```

---

## Status Values

- `pending`: Request is waiting for student response
- `accepted`: Request was accepted by student
- `rejected`: Request was rejected by student

---

## Error Codes

- `400 Bad Request`: Invalid request data
- `403 Forbidden`: User doesn't have permission
- `404 Not Found`: Resource not found
- `500 Internal Server Error`: Server error

---

## Frontend Usage

See `static/js/parent-link-hooks.js` for JavaScript utility classes:

- `ParentLinkRequestManager`: Handles validation, sending requests, and polling
- `StudentNotificationPoller`: Polls for new requests (student side)

**Example Usage:**

```javascript
const linkManager = new ParentLinkRequestManager({
    onValidation: (data) => {
        console.log('Validation result:', data);
    },
    onRequestSent: (request) => {
        console.log('Request sent:', request);
    },
    onRequestError: (error) => {
        console.error('Error:', error);
    },
    onStatusUpdate: (data) => {
        console.log('Status updated:', data);
    }
});

// Validate username
await linkManager.validateUsername('student11');

// Send request
await linkManager.sendRequest('student11', 'Optional message');

// Get pending requests
const result = await linkManager.getPendingRequests();
```

---

## Polling Fallback

If WebSockets are unavailable, the frontend automatically falls back to polling:

- Poll interval: 3 seconds (configurable)
- Max attempts: 20 (1 minute total)
- Automatically stops when request status changes from 'pending'

This ensures updates are received even without WebSocket support.

---

## Security Notes

1. All endpoints require authentication
2. Parents can only validate/send requests to students
3. Students can only view/accept/reject requests sent to them
4. Parents can only view requests they sent
5. CSRF protection is enforced on all POST requests

