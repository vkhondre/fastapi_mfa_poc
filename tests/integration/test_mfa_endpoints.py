"""
Integration tests for MFA endpoints.
Tests /mfa/enable and /mfa/verify-setup endpoints.
"""
import pytest
from unittest.mock import patch, MagicMock
from resources.models import MFAEnrollment, OTPCode
from resources.mfa_service import create_otp_code


@pytest.mark.integration
def test_mfa_enable_endpoint_success(client, authenticated_token, test_user, db):
    """Test successful MFA enable request."""
    with patch('resources.mfa_service.send_otp_email') as mock_email:
        mock_email.return_value = True
        
        response = client.post(
            "/mfa/enable",
            headers={"Authorization": f"Bearer {authenticated_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "OTP code sent to your email"
        assert data["otp_sent"] is True
        
        # Verify enrollment record created
        enrollment = db.query(MFAEnrollment).filter(MFAEnrollment.user_id == test_user.id).first()
        assert enrollment is not None
        assert enrollment.enabled is False
        
        # Verify OTP code created
        otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
        assert otp_record is not None
        assert otp_record.purpose == "setup"
        
        mock_email.assert_called_once()


@pytest.mark.integration
def test_mfa_enable_endpoint_already_enabled(client, authenticated_token, test_user, db):
    """Test MFA enable when already enabled."""
    # Create enrollment with MFA enabled
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    response = client.post(
        "/mfa/enable",
        headers={"Authorization": f"Bearer {authenticated_token}"}
    )
    
    assert response.status_code == 400
    data = response.json()
    assert "already enabled" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_enable_endpoint_rate_limited(client, authenticated_token, test_user, db):
    """Test MFA enable rate limiting."""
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


@pytest.mark.integration
def test_mfa_enable_endpoint_unauthorized(client):
    """Test MFA enable without authentication."""
    response = client.post("/mfa/enable")
    
    assert response.status_code == 401


@pytest.mark.integration
def test_mfa_verify_setup_endpoint_success(client, authenticated_token, test_user, db):
    """Test successful MFA setup verification."""
    # Create enrollment and OTP code
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=False)
    db.add(enrollment)
    db.commit()
    
    otp_code = create_otp_code(db, test_user.id, "setup")
    
    response = client.post(
        "/mfa/verify-setup",
        headers={"Authorization": f"Bearer {authenticated_token}"},
        json={"otp_code": otp_code}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "MFA enabled successfully"
    assert data["mfa_enabled"] is True
    
    # Verify enrollment is enabled
    db.refresh(enrollment)
    assert enrollment.enabled is True
    assert enrollment.enrolled_at is not None


@pytest.mark.integration
def test_mfa_verify_setup_endpoint_invalid_otp(client, authenticated_token, test_user, db):
    """Test MFA setup verification with invalid OTP."""
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=False)
    db.add(enrollment)
    db.commit()
    
    create_otp_code(db, test_user.id, "setup")
    
    response = client.post(
        "/mfa/verify-setup",
        headers={"Authorization": f"Bearer {authenticated_token}"},
        json={"otp_code": "000000"}
    )
    
    assert response.status_code == 400
    data = response.json()
    assert "invalid" in data["detail"].lower() or "incorrect" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_verify_setup_endpoint_expired_otp(client, authenticated_token, test_user, db):
    """Test MFA setup verification with expired OTP."""
    from datetime import datetime, timedelta
    
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=False)
    db.add(enrollment)
    db.commit()
    
    otp_code = create_otp_code(db, test_user.id, "setup")
    # Manually expire the OTP
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    otp_record.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    
    response = client.post(
        "/mfa/verify-setup",
        headers={"Authorization": f"Bearer {authenticated_token}"},
        json={"otp_code": otp_code}
    )
    
    assert response.status_code == 400
    data = response.json()
    assert "expired" in data["detail"].lower() or "invalid" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_verify_setup_endpoint_exceeded_attempts(client, authenticated_token, test_user, db):
    """Test MFA setup verification after exceeding attempts."""
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=False)
    db.add(enrollment)
    db.commit()
    
    create_otp_code(db, test_user.id, "setup")
    
    # Try wrong code 3 times
    for _ in range(3):
        response = client.post(
            "/mfa/verify-setup",
            headers={"Authorization": f"Bearer {authenticated_token}"},
            json={"otp_code": "000000"}
        )
        assert response.status_code == 400
    
    # Fourth attempt should fail
    response = client.post(
        "/mfa/verify-setup",
        headers={"Authorization": f"Bearer {authenticated_token}"},
        json={"otp_code": "000000"}
    )
    
    assert response.status_code == 400
    data = response.json()
    assert "attempts" in data["detail"].lower() or "invalidated" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_resend_otp_setup_success(client, authenticated_token, test_user, db):
    """Test successful OTP resend for setup."""
    # Create enrollment and initial OTP
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=False)
    db.add(enrollment)
    db.commit()
    
    initial_otp = create_otp_code(db, test_user.id, "setup")
    initial_otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    
    with patch('resources.mfa_service.send_otp_email') as mock_email:
        mock_email.return_value = True
        
        response = client.post(
            "/mfa/resend-otp",
            headers={"Authorization": f"Bearer {authenticated_token}"},
            json={"purpose": "setup"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "New OTP code sent to your email"
        assert data["otp_sent"] is True
        
        # Verify old OTP is invalidated
        db.refresh(initial_otp_record)
        assert initial_otp_record.invalidated is True
        
        # Verify new OTP was created
        new_otp_records = db.query(OTPCode).filter(
            OTPCode.user_id == test_user.id,
            OTPCode.invalidated == False
        ).all()
        assert len(new_otp_records) == 1
        assert new_otp_records[0].id != initial_otp_record.id
        
        mock_email.assert_called_once()


@pytest.mark.integration
def test_mfa_resend_otp_login_success(client, test_user, db):
    """Test successful OTP resend for login."""
    from resources.auth import create_intermediate_token
    
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    initial_otp = create_otp_code(db, test_user.id, "login")
    initial_otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    intermediate_token = create_intermediate_token({"sub": test_user.email})
    
    with patch('resources.mfa_service.send_otp_email') as mock_email:
        mock_email.return_value = True
        
        response = client.post(
            "/mfa/resend-otp",
            json={
                "purpose": "login",
                "intermediate_token": intermediate_token
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "New OTP code sent to your email"
        assert data["otp_sent"] is True
        
        # Verify old OTP is invalidated
        db.refresh(initial_otp_record)
        assert initial_otp_record.invalidated is True
        
        mock_email.assert_called_once()


@pytest.mark.integration
def test_mfa_resend_otp_setup_rate_limited(client, authenticated_token, test_user, db):
    """Test that resend OTP counts toward rate limit."""
    from resources.rate_limiter import rate_limiter
    
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=False)
    db.add(enrollment)
    db.commit()
    
    # Exhaust rate limit
    for _ in range(3):
        rate_limiter.is_allowed(test_user.id)
    
    with patch('resources.mfa_service.send_otp_email'):
        response = client.post(
            "/mfa/resend-otp",
            headers={"Authorization": f"Bearer {authenticated_token}"},
            json={"purpose": "setup"}
        )
        
        assert response.status_code == 429
        data = response.json()
        assert "rate limit" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_resend_otp_login_invalid_token(client, test_user, db):
    """Test resend OTP for login with invalid intermediate token."""
    response = client.post(
        "/mfa/resend-otp",
        json={
            "purpose": "login",
            "intermediate_token": "invalid_token"
        }
    )
    
    assert response.status_code == 401
    data = response.json()
    assert "invalid" in data["detail"].lower() or "token" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_resend_otp_setup_unauthorized(client):
    """Test resend OTP for setup without authentication."""
    response = client.post(
        "/mfa/resend-otp",
        json={"purpose": "setup"}
    )
    
    assert response.status_code == 401


@pytest.mark.integration
def test_mfa_resend_otp_login_missing_token(client):
    """Test resend OTP for login without intermediate token."""
    response = client.post(
        "/mfa/resend-otp",
        json={"purpose": "login"}
    )
    
    assert response.status_code == 400
    data = response.json()
    assert "intermediate_token" in data["detail"].lower() or "required" in data["detail"].lower()
