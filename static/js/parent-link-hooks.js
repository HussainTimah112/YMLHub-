/**
 * Parent-Student Linking Frontend Hooks and Utilities
 * Provides client-side validation, optimistic UI updates, and polling fallback
 */

// Configuration
const PARENT_LINK_CONFIG = {
    VALIDATION_DEBOUNCE_MS: 500,
    POLL_INTERVAL_MS: 3000, // 3 seconds
    MAX_POLL_ATTEMPTS: 20, // 1 minute total
    API_BASE: '/accounts/api/parent-link'
};

/**
 * Get CSRF token from cookies
 */
function getCSRFToken() {
    const name = 'csrftoken';
    const cookies = document.cookie.split(';');
    for (let cookie of cookies) {
        const [key, value] = cookie.trim().split('=');
        if (key === name) {
            return decodeURIComponent(value);
        }
    }
    return '';
}

/**
 * Parent Link Request Manager
 * Handles client-side validation, API calls, and optimistic UI updates
 */
class ParentLinkRequestManager {
    constructor(options = {}) {
        this.options = { ...PARENT_LINK_CONFIG, ...options };
        this.validationTimeout = null;
        this.pollInterval = null;
        this.pollAttempts = 0;
        this.currentRequestId = null;
        
        // Callbacks
        this.onValidation = options.onValidation || (() => {});
        this.onRequestSent = options.onRequestSent || (() => {});
        this.onRequestError = options.onRequestError || (() => {});
        this.onStatusUpdate = options.onStatusUpdate || (() => {});
        this.onPollComplete = options.onPollComplete || (() => {});
    }

    /**
     * Validate student username with debouncing
     */
    async validateUsername(username) {
        // Clear existing timeout
        if (this.validationTimeout) {
            clearTimeout(this.validationTimeout);
        }

        return new Promise((resolve) => {
            this.validationTimeout = setTimeout(async () => {
                if (!username || username.trim().length < 3) {
                    resolve({
                        valid: false,
                        message: "Username must be at least 3 characters."
                    });
                    return;
                }

                try {
                    const url = `${this.options.API_BASE}/validate/?username=${encodeURIComponent(username.trim())}`;
                    console.log('Validating username:', url);
                    
                    const response = await fetch(url, {
                        method: 'GET',
                        headers: {
                            'X-CSRFToken': getCSRFToken(),
                        },
                        credentials: 'include'
                    });

                    if (!response.ok) {
                        // Try to get error message from response
                        let errorMsg = "Validation failed.";
                        try {
                            const errorData = await response.json();
                            errorMsg = errorData.error || errorData.message || errorMsg;
                        } catch (e) {
                            errorMsg = `Server error (${response.status}): ${response.statusText}`;
                        }
                        console.error('Validation failed:', response.status, errorMsg);
                        resolve({
                            valid: false,
                            message: errorMsg
                        });
                        return;
                    }

                    const data = await response.json();
                    this.onValidation(data);
                    resolve(data);
                } catch (error) {
                    console.error('Validation error:', error);
                    // More specific error messages
                    let errorMsg = "Validation failed.";
                    if (error.message.includes('Failed to fetch') || error.message.includes('NetworkError')) {
                        errorMsg = `Cannot connect to server. Please check if the server is running. (${error.message})`;
                    } else if (error.message.includes('404')) {
                        errorMsg = "API endpoint not found. Please contact support.";
                    } else {
                        errorMsg = `Error: ${error.message}`;
                    }
                    resolve({
                        valid: false,
                        message: errorMsg
                    });
                }
            }, this.options.VALIDATION_DEBOUNCE_MS);
        });
    }

    /**
     * Send link request with optimistic UI update
     */
    async sendRequest(studentUsername, message = '') {
        try {
            // Optimistic UI update - add to pending list immediately
            const optimisticRequest = {
                id: 'temp-' + Date.now(),
                student_username: studentUsername,
                message: message,
                status: 'pending',
                requested_at: new Date().toISOString(),
                isOptimistic: true
            };
            this.onRequestSent(optimisticRequest);

            const url = `${this.options.API_BASE}/request/`;
            console.log('Sending request to:', url);
            
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCSRFToken(),
                },
                credentials: 'include',
                body: JSON.stringify({
                    student_username: studentUsername.trim(),
                    message: message.trim()
                })
            });

            // Check content type first - if HTML, it's an error page
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                // Server returned HTML (error page) instead of JSON
                let errorMsg = "Server returned an error page instead of JSON response.";
                try {
                    const text = await response.text();
                    console.error('API returned HTML instead of JSON:', text.substring(0, 200));
                    // Try to extract error from HTML if possible
                    if (text.includes('<title>')) {
                        const titleMatch = text.match(/<title>(.*?)<\/title>/i);
                        if (titleMatch) {
                            errorMsg = `Server error: ${titleMatch[1]}`;
                        }
                    }
                } catch (e) {
                    errorMsg = `Server error (${response.status}): ${response.statusText}. The API endpoint may be misconfigured.`;
                }
                console.error('API error: Unexpected token <DOCTYPE is not valid JSON. Trying form submission.');
                this.onRequestError(errorMsg);
                return { success: false, error: errorMsg };
            }

            if (!response.ok) {
                // Response is JSON but status is not OK
                let errorMsg = "Failed to send request.";
                try {
                    const errorData = await response.json();
                    errorMsg = errorData.error || errorData.message || errorMsg;
                } catch (e) {
                    errorMsg = `Server error (${response.status}): ${response.statusText}`;
                }
                console.error('Request failed:', response.status, errorMsg);
                this.onRequestError(errorMsg);
                return { success: false, error: errorMsg };
            }

            // Parse JSON response
            let data;
            try {
                const text = await response.text();
                data = JSON.parse(text);
            } catch (e) {
                console.error('Failed to parse JSON response:', e);
                this.onRequestError("Server returned invalid JSON. Please try again.");
                return { success: false, error: "Invalid response from server." };
            }

            if (data.success) {
                // Replace optimistic request with real one
                this.currentRequestId = data.request_id;
                this.onRequestSent(data.request);
                
                // Start polling for status updates (fallback if WebSockets not available)
                this.startPolling(data.request_id);
                
                return { success: true, data: data.request, message: data.message };
            } else {
                // Remove optimistic request on error
                const errorMsg = data.error || "Failed to send request.";
                this.onRequestError(errorMsg);
                return { success: false, error: errorMsg };
            }
        } catch (error) {
            console.error('Request error:', error);
            // More specific error messages
            let errorMsg = "Failed to send request.";
            if (error.message.includes('Failed to fetch') || error.message.includes('NetworkError')) {
                errorMsg = `Cannot connect to server. Please check if the server is running at ${window.location.origin}.`;
            } else if (error.message.includes('404')) {
                errorMsg = "API endpoint not found. The request URL may be incorrect.";
            } else if (error.message.includes('403') || error.message.includes('401')) {
                errorMsg = "Authentication required. Please refresh the page and try again.";
            } else {
                errorMsg = `Error: ${error.message}`;
            }
            this.onRequestError(errorMsg);
            return { success: false, error: errorMsg };
        }
    }

    /**
     * Poll for request status updates (fallback when WebSockets unavailable)
     */
    startPolling(requestId) {
        if (this.pollInterval) {
            clearInterval(this.pollInterval);
        }

        this.pollAttempts = 0;
        this.currentRequestId = requestId;

        this.pollInterval = setInterval(async () => {
            if (this.pollAttempts >= this.options.MAX_POLL_ATTEMPTS) {
                this.stopPolling();
                this.onPollComplete({ timeout: true });
                return;
            }

            try {
                const response = await fetch(
                    `${this.options.API_BASE}/status/${requestId}/`,
                    {
                        method: 'GET',
                        headers: {
                            'X-CSRFToken': getCSRFToken(),
                        },
                        credentials: 'include'
                    }
                );

                const data = await response.json();

                if (response.ok) {
                    this.onStatusUpdate(data);
                    
                    // Stop polling if request is no longer pending
                    if (data.status !== 'pending') {
                        this.stopPolling();
                        this.onPollComplete({ status: data.status });
                    }
                }

                this.pollAttempts++;
            } catch (error) {
                console.error('Polling error:', error);
                this.pollAttempts++;
            }
        }, this.options.POLL_INTERVAL_MS);
    }

    /**
     * Stop polling
     */
    stopPolling() {
        if (this.pollInterval) {
            clearInterval(this.pollInterval);
            this.pollInterval = null;
        }
        this.pollAttempts = 0;
    }

    /**
     * Get all pending requests
     */
    async getPendingRequests() {
        try {
            const response = await fetch(`${this.options.API_BASE}/requests/`, {
                method: 'GET',
                headers: {
                    'X-CSRFToken': getCSRFToken(),
                },
                credentials: 'include'
            });

            const data = await response.json();
            return response.ok ? { success: true, data } : { success: false, error: data.error };
        } catch (error) {
            console.error('Get requests error:', error);
            return { success: false, error: "Failed to fetch requests." };
        }
    }

    /**
     * Cleanup
     */
    destroy() {
        if (this.validationTimeout) {
            clearTimeout(this.validationTimeout);
        }
        this.stopPolling();
    }
}

/**
 * Student Notification Poller
 * Polls for new parent link requests (student side)
 */
class StudentNotificationPoller {
    constructor(options = {}) {
        this.options = {
            POLL_INTERVAL_MS: 5000, // 5 seconds
            ...options
        };
        this.pollInterval = null;
        this.onNewRequest = options.onNewRequest || (() => {});
        this.onRequestUpdate = options.onRequestUpdate || (() => {});
    }

    /**
     * Start polling for new requests
     */
    start() {
        if (this.pollInterval) {
            return;
        }

        this.pollInterval = setInterval(async () => {
            try {
                const response = await fetch('/accounts/api/parent-link/requests/', {
                    method: 'GET',
                    headers: {
                        'X-CSRFToken': getCSRFToken(),
                    },
                    credentials: 'include'
                });

                const data = await response.json();
                
                if (response.ok && data.requests) {
                    // Notify about new/updated requests
                    data.requests.forEach(request => {
                        this.onRequestUpdate(request);
                    });
                }
            } catch (error) {
                console.error('Notification polling error:', error);
            }
        }, this.options.POLL_INTERVAL_MS);
    }

    /**
     * Stop polling
     */
    stop() {
        if (this.pollInterval) {
            clearInterval(this.pollInterval);
            this.pollInterval = null;
        }
    }

    /**
     * Cleanup
     */
    destroy() {
        this.stop();
    }
}

// Export for use in other scripts
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { ParentLinkRequestManager, StudentNotificationPoller };
}

// Make available globally
window.ParentLinkRequestManager = ParentLinkRequestManager;
window.StudentNotificationPoller = StudentNotificationPoller;

