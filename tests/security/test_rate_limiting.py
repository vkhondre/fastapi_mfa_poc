"""
Security tests for rate limiting.
Tests rate limiting enforcement on MFA endpoints.
"""
import pytest
from unittest.mock import patch
from resources.rate_limiter import RateLimiter, rate_limiter


@pytest.mark.security
def test_rate_limiter_allows_requests_within_limit():
    """Test that rate limiter allows requests within the limit."""
    limiter = RateLimiter(max_requests=3, window_minutes=15)
    user_id = 1
    
    # First 3 requests should be allowed
    assert limiter.is_allowed(user_id) is True
    assert limiter.is_allowed(user_id) is True
    assert limiter.is_allowed(user_id) is True


@pytest.mark.security
def test_rate_limiter_blocks_requests_exceeding_limit():
    """Test that rate limiter blocks requests exceeding the limit."""
    limiter = RateLimiter(max_requests=3, window_minutes=15)
    user_id = 1
    
    # Exhaust the limit
    for _ in range(3):
        limiter.is_allowed(user_id)
    
    # Fourth request should be blocked
    assert limiter.is_allowed(user_id) is False


@pytest.mark.security
def test_rate_limiter_returns_429_on_limit_exceeded(client, authenticated_token, test_user, db):
    """Test that MFA endpoint returns 429 when rate limit is exceeded."""
    from resources.rate_limiter import rate_limiter
    
    # Exhaust rate limit
    for _ in range(3):
        rate_limiter.is_allowed(test_user.id)
    
    with patch('resources.mfa_service.send_otp_email'):
        response = client.post(
            "/mfa/enable",
            headers={"Authorization": f"Bearer {authenticated_token}"}
        )
        
        assert response.status_code == 429
        data = response.json()
        assert "rate limit" in data["detail"].lower()


@pytest.mark.security
def test_rate_limiter_resets_after_window():
    """Test that rate limiter resets after time window."""
    from datetime import datetime, timedelta
    from unittest.mock import patch
    
    limiter = RateLimiter(max_requests=3, window_minutes=15)
    user_id = 1
    
    # Exhaust the limit
    for _ in range(3):
        limiter.is_allowed(user_id)
    
    # Should be blocked
    assert limiter.is_allowed(user_id) is False
    
    # Simulate time passing (move oldest request outside window)
    if limiter._requests[user_id]:
        limiter._requests[user_id][0] = datetime.utcnow() - timedelta(minutes=16)
    
    # Should be allowed again
    assert limiter.is_allowed(user_id) is True


@pytest.mark.security
def test_rate_limiter_per_user_isolation():
    """Test that rate limiting is isolated per user."""
    limiter = RateLimiter(max_requests=3, window_minutes=15)
    
    # User 1 exhausts limit
    for _ in range(3):
        limiter.is_allowed(1)
    assert limiter.is_allowed(1) is False
    
    # User 2 should still be allowed
    assert limiter.is_allowed(2) is True
    assert limiter.is_allowed(2) is True
    assert limiter.is_allowed(2) is True


@pytest.mark.security
def test_resend_otp_rate_limiting(client, authenticated_token, test_user, db):
    """Test that resend OTP requests count toward rate limit."""
    from resources.models import MFAEnrollment
    from resources.rate_limiter import rate_limiter
    
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=False)
    db.add(enrollment)
    db.commit()
    
    # Make 2 requests (should be allowed)
    with patch('resources.mfa_service.send_otp_email'):
        for _ in range(2):
            response = client.post(
                "/mfa/resend-otp",
                headers={"Authorization": f"Bearer {authenticated_token}"},
                json={"purpose": "setup"}
            )
            assert response.status_code == 200
    
    # Third request should still be allowed (total 3)
    with patch('resources.mfa_service.send_otp_email'):
        response = client.post(
            "/mfa/resend-otp",
            headers={"Authorization": f"Bearer {authenticated_token}"},
            json={"purpose": "setup"}
        )
        assert response.status_code == 200
    
    # Fourth request should be rate limited
    with patch('resources.mfa_service.send_otp_email'):
        response = client.post(
            "/mfa/resend-otp",
            headers={"Authorization": f"Bearer {authenticated_token}"},
            json={"purpose": "setup"}
        )
        assert response.status_code == 429
