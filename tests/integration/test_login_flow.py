"""
Integration tests for login flow with MFA.
Tests modified /login endpoint and MFA verification during login.
"""
import pytest
from unittest.mock import patch
from resources.models import MFAEnrollment
from resources.mfa_service import create_otp_code
from resources.auth import create_intermediate_token, decode_access_token


@pytest.mark.integration
def test_login_without_mfa_returns_final_token(client, test_user, db):
    """Test that login without MFA returns final access token (existing behavior)."""
    # User has no MFA enrollment or MFA disabled
    response = client.post(
        "/login",
        json={"email": "test@example.com", "password": "testpassword123"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    
    # Verify it's a final token (no mfa_pending flag)
    token = data["access_token"]
    payload = decode_access_token(token)
    assert payload is not None
    assert "mfa_pending" not in payload or payload.get("mfa_pending") is False


@pytest.mark.integration
def test_login_with_mfa_returns_intermediate_token(client, test_user, db):
    """Test that login with MFA enabled returns intermediate token."""
    # Enable MFA for user
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    with patch('resources.mfa_service.send_otp_email') as mock_email:
        mock_email.return_value = True
        
        response = client.post(
            "/login",
            json={"email": "test@example.com", "password": "testpassword123"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "intermediate_token" in data
        assert "mfa_required" in data
        assert data["mfa_required"] is True
        
        # Verify it's an intermediate token (has mfa_pending flag)
        token = data["intermediate_token"]
        payload = decode_access_token(token)
        assert payload is not None
        assert payload.get("mfa_pending") is True
        
        # Verify OTP was sent
        mock_email.assert_called_once()


@pytest.mark.integration
def test_login_with_mfa_sends_otp_email(client, test_user, db):
    """Test that login with MFA sends OTP code to user's email."""
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    with patch('resources.mfa_service.send_otp_email') as mock_email:
        mock_email.return_value = True
        
        response = client.post(
            "/login",
            json={"email": "test@example.com", "password": "testpassword123"}
        )
        
        assert response.status_code == 200
        mock_email.assert_called_once()
        call_args = mock_email.call_args
        assert call_args[0][0] == "test@example.com"  # email
        assert call_args[0][1] is not None  # OTP code
        assert call_args[0][2] == "login"  # purpose


@pytest.mark.integration
def test_mfa_verify_login_success(client, test_user, db):
    """Test successful MFA verification during login."""
    # Enable MFA and create OTP
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    otp_code = create_otp_code(db, test_user.id, "login")
    intermediate_token = create_intermediate_token({"sub": test_user.email})
    
    response = client.post(
        "/mfa/verify-login",
        json={
            "intermediate_token": intermediate_token,
            "otp_code": otp_code
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    
    # Verify it's a final token (no mfa_pending flag)
    token = data["access_token"]
    payload = decode_access_token(token)
    assert payload is not None
    assert "mfa_pending" not in payload or payload.get("mfa_pending") is False


@pytest.mark.integration
def test_mfa_verify_login_invalid_otp(client, test_user, db):
    """Test MFA login verification with invalid OTP."""
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    create_otp_code(db, test_user.id, "login")
    intermediate_token = create_intermediate_token({"sub": test_user.email})
    
    response = client.post(
        "/mfa/verify-login",
        json={
            "intermediate_token": intermediate_token,
            "otp_code": "000000"
        }
    )
    
    assert response.status_code == 400
    data = response.json()
    assert "invalid" in data["detail"].lower() or "incorrect" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_verify_login_expired_otp(client, test_user, db):
    """Test MFA login verification with expired OTP."""
    from datetime import datetime, timedelta
    
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    otp_code = create_otp_code(db, test_user.id, "login")
    # Manually expire the OTP
    from resources.models import OTPCode
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    otp_record.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    
    intermediate_token = create_intermediate_token({"sub": test_user.email})
    
    response = client.post(
        "/mfa/verify-login",
        json={
            "intermediate_token": intermediate_token,
            "otp_code": otp_code
        }
    )
    
    assert response.status_code == 400
    data = response.json()
    assert "expired" in data["detail"].lower() or "invalid" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_verify_login_invalid_intermediate_token(client, test_user, db):
    """Test MFA login verification with invalid intermediate token."""
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    otp_code = create_otp_code(db, test_user.id, "login")
    
    response = client.post(
        "/mfa/verify-login",
        json={
            "intermediate_token": "invalid_token",
            "otp_code": otp_code
        }
    )
    
    assert response.status_code == 401
    data = response.json()
    assert "invalid" in data["detail"].lower() or "token" in data["detail"].lower()


@pytest.mark.integration
def test_mfa_verify_login_expired_intermediate_token(client, test_user, db):
    """Test MFA login verification with expired intermediate token."""
    from datetime import datetime, timedelta
    from jose import jwt
    import os
    
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    otp_code = create_otp_code(db, test_user.id, "login")
    
    # Create expired intermediate token
    secret_key = os.getenv("SECRET_KEY", "super-secret-key")
    expired_token = jwt.encode(
        {
            "sub": test_user.email,
            "mfa_pending": True,
            "exp": datetime.utcnow() - timedelta(minutes=1)
        },
        secret_key,
        algorithm="HS256"
    )
    
    response = client.post(
        "/mfa/verify-login",
        json={
            "intermediate_token": expired_token,
            "otp_code": otp_code
        }
    )
    
    assert response.status_code == 401
    data = response.json()
    assert "expired" in data["detail"].lower() or "invalid" in data["detail"].lower()
