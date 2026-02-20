"""
Integration tests for administrative MFA rollback.
Tests that users can login without MFA after rollback.
"""
import pytest
from resources.models import MFAEnrollment
from resources.admin_rollback import disable_mfa_for_user


@pytest.mark.integration
def test_user_can_login_without_mfa_after_rollback(client, test_user, db):
    """Test that user can login without MFA after administrative rollback."""
    # Enable MFA for user
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    # Verify MFA is enabled
    assert enrollment.enabled is True
    
    # Perform administrative rollback
    result = disable_mfa_for_user(db, test_user.id)
    assert result is True
    
    # Verify MFA is disabled
    db.refresh(enrollment)
    assert enrollment.enabled is False
    
    # User should be able to login without MFA (returns final token directly)
    response = client.post(
        "/login",
        json={"email": "test@example.com", "password": "testpassword123"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    
    # Should NOT return intermediate token
    assert "intermediate_token" not in data
    assert "mfa_required" not in data


@pytest.mark.integration
def test_rollback_preserves_enrollment_timestamp(client, test_user, db):
    """Test that rollback preserves the enrollment timestamp."""
    from datetime import datetime
    
    # Enable MFA with specific timestamp
    original_timestamp = datetime.utcnow()
    enrollment = MFAEnrollment(
        user_id=test_user.id,
        enabled=True,
        enrolled_at=original_timestamp
    )
    db.add(enrollment)
    db.commit()
    
    # Perform rollback
    disable_mfa_for_user(db, test_user.id)
    
    # Verify timestamp is preserved
    db.refresh(enrollment)
    assert enrollment.enabled is False
    assert enrollment.enrolled_at == original_timestamp
