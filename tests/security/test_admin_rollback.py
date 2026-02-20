"""
Security tests for administrative MFA rollback.
Tests that rollback actions are logged and not exposed via API.
"""
import pytest
import logging
from unittest.mock import patch
from resources.models import MFAEnrollment
from resources.admin_rollback import disable_mfa_for_user


@pytest.mark.security
def test_admin_rollback_logs_action(db, test_user):
    """Test that administrative rollback actions are logged."""
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    with patch('resources.admin_rollback.logger') as mock_logger:
        disable_mfa_for_user(db, test_user.id)
        
        # Verify logging occurred
        assert mock_logger.info.called
        log_call = mock_logger.info.call_args[0][0]
        assert "disable" in log_call.lower() or "rollback" in log_call.lower()
        assert str(test_user.id) in log_call


@pytest.mark.security
def test_admin_rollback_not_exposed_via_api(client, test_user, db):
    """Test that admin rollback is not exposed via API endpoint."""
    # There should be no /mfa/disable or /admin/disable-mfa endpoint
    # Try common endpoint patterns
    
    # Try authenticated endpoint
    response = client.post(
        "/mfa/disable",
        headers={"Authorization": "Bearer fake_token"},
        json={"user_id": test_user.id}
    )
    # Should return 404 (endpoint doesn't exist) or 405 (method not allowed)
    assert response.status_code in [404, 405]
    
    # Try admin endpoint
    response = client.post(
        "/admin/disable-mfa",
        json={"user_id": test_user.id}
    )
    assert response.status_code in [404, 405]


@pytest.mark.security
def test_admin_rollback_requires_code_access():
    """Test that admin rollback requires direct code access (not API)."""
    # This is a code-based function, not an API endpoint
    # The function should be importable and callable directly
    from resources.admin_rollback import disable_mfa_for_user
    
    # Function should exist and be callable
    assert callable(disable_mfa_for_user)
    
    # Function signature should require database session and user_id
    import inspect
    sig = inspect.signature(disable_mfa_for_user)
    params = list(sig.parameters.keys())
    assert "db" in params
    assert "user_id" in params
