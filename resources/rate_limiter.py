"""
Rate limiter for MFA OTP requests.
In-memory implementation tracking requests per user per time window.
"""
from datetime import datetime, timedelta
from typing import Dict, List
from collections import defaultdict

# Rate limiting configuration
MAX_REQUESTS = 3
WINDOW_MINUTES = 15


class RateLimiter:
    """
    In-memory rate limiter for OTP requests.
    Tracks request timestamps per user and enforces limits.
    """
    
    def __init__(self, max_requests: int = MAX_REQUESTS, window_minutes: int = WINDOW_MINUTES):
        """
        Initialize rate limiter.
        
        Args:
            max_requests: Maximum number of requests allowed per window
            window_minutes: Time window in minutes
        """
        self.max_requests = max_requests
        self.window_minutes = window_minutes
        self._requests: Dict[int, List[datetime]] = defaultdict(list)
    
    def is_allowed(self, user_id: int) -> bool:
        """
        Check if a request is allowed for the given user.
        
        Args:
            user_id: User ID to check
        
        Returns:
            True if request is allowed, False if rate limit exceeded
        """
        now = datetime.utcnow()
        window_start = now - timedelta(minutes=self.window_minutes)
        
        # Get user's request timestamps
        user_requests = self._requests[user_id]
        
        # Remove old requests outside the window
        user_requests[:] = [req_time for req_time in user_requests if req_time > window_start]
        
        # Check if limit exceeded
        if len(user_requests) >= self.max_requests:
            return False
        
        # Add current request
        user_requests.append(now)
        return True
    
    def get_remaining_requests(self, user_id: int) -> int:
        """
        Get the number of remaining requests for a user in the current window.
        
        Args:
            user_id: User ID to check
        
        Returns:
            Number of remaining requests (0 if limit exceeded)
        """
        now = datetime.utcnow()
        window_start = now - timedelta(minutes=self.window_minutes)
        
        user_requests = self._requests[user_id]
        user_requests[:] = [req_time for req_time in user_requests if req_time > window_start]
        
        remaining = self.max_requests - len(user_requests)
        return max(0, remaining)
    
    def get_reset_time(self, user_id: int) -> datetime:
        """
        Get the time when the rate limit window resets for a user.
        
        Args:
            user_id: User ID to check
        
        Returns:
            Datetime when the window resets
        """
        user_requests = self._requests[user_id]
        if not user_requests:
            return datetime.utcnow()
        
        # Find the oldest request in the current window
        now = datetime.utcnow()
        window_start = now - timedelta(minutes=self.window_minutes)
        valid_requests = [req_time for req_time in user_requests if req_time > window_start]
        
        if not valid_requests:
            return datetime.utcnow()
        
        oldest_request = min(valid_requests)
        return oldest_request + timedelta(minutes=self.window_minutes)
    
    def cleanup_old_entries(self):
        """
        Remove old entries that are outside the time window.
        This helps prevent memory growth over time.
        """
        now = datetime.utcnow()
        window_start = now - timedelta(minutes=self.window_minutes)
        
        users_to_remove = []
        for user_id, requests in self._requests.items():
            requests[:] = [req_time for req_time in requests if req_time > window_start]
            if not requests:
                users_to_remove.append(user_id)
        
        for user_id in users_to_remove:
            del self._requests[user_id]


# Global rate limiter instance
rate_limiter = RateLimiter()
