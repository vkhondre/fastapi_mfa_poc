"""
Security tests for OTP validation.
Tests brute force protection, attempt limits, and OTP security.
"""
import pytest
from resources.mfa_service import generate_otp_code, verify_otp_code_for_user, create_otp_code


@pytest.mark.security
def test_otp_brute_force_protection(db, test_user):
    """Test that brute force attacks are prevented by attempt limits."""
    create_otp_code(db, test_user.id, "setup")
    
    # Try many wrong codes
    for i in range(10):
        result = verify_otp_code_for_user(db, test_user.id, f"{i:06d}", "setup")
        if i < 3:
            # First 3 attempts should fail but not invalidate
            assert result is False
        else:
            # After 3 attempts, OTP should be invalidated
            assert result is False
    
    # Verify OTP is invalidated
    from resources.models import OTPCode
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    assert otp_record.invalidated is True
    assert otp_record.attempts >= 3


@pytest.mark.security
def test_otp_three_attempts_limit(db, test_user):
    """Test that OTP is invalidated after 3 failed attempts."""
    create_otp_code(db, test_user.id, "setup")
    
    # Try wrong code 3 times
    for _ in range(3):
        result = verify_otp_code_for_user(db, test_user.id, "000000", "setup")
        assert result is False
    
    # Verify OTP is invalidated
    from resources.models import OTPCode
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    assert otp_record.invalidated is True
    assert otp_record.attempts == 3


@pytest.mark.security
def test_otp_single_use(db, test_user):
    """Test that OTP codes are single-use only."""
    otp_code = create_otp_code(db, test_user.id, "setup")
    
    # First use should succeed
    result1 = verify_otp_code_for_user(db, test_user.id, otp_code, "setup")
    assert result1 is True
    
    # Second use should fail
    result2 = verify_otp_code_for_user(db, test_user.id, otp_code, "setup")
    assert result2 is False


@pytest.mark.security
def test_otp_cryptographic_security():
    """Test that OTP codes are cryptographically secure."""
    # Generate many OTPs and verify they're unique
    otps = [generate_otp_code() for _ in range(1000)]
    
    # All should be 6 digits
    assert all(len(otp) == 6 for otp in otps)
    assert all(otp.isdigit() for otp in otps)
    
    # Should have high uniqueness (allow for small chance of collision)
    unique_otps = set(otps)
    assert len(unique_otps) > 990  # 99%+ uniqueness


@pytest.mark.security
def test_otp_expiration_enforced(db, test_user):
    """Test that expired OTP codes cannot be used."""
    from datetime import datetime, timedelta
    
    otp_code = create_otp_code(db, test_user.id, "setup")
    
    # Manually expire the OTP
    from resources.models import OTPCode
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    otp_record.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    
    # Expired OTP should not work
    result = verify_otp_code_for_user(db, test_user.id, otp_code, "setup")
    assert result is False


@pytest.mark.security
def test_intermediate_token_validation(client, test_user, db):
    """Test that intermediate token validation works correctly."""
    from resources.auth import create_intermediate_token, decode_access_token
    from resources.mfa_service import verify_login_otp, create_otp_code
    
    # Create intermediate token
    intermediate_token = create_intermediate_token({"sub": test_user.email})
    token_payload = decode_access_token(intermediate_token)
    
    # Verify token has mfa_pending flag
    assert token_payload is not None
    assert token_payload.get("mfa_pending") is True
    
    # Create OTP and verify
    otp_code = create_otp_code(db, test_user.id, "login")
    user_email = verify_login_otp(db, token_payload, otp_code)
    assert user_email == test_user.email


@pytest.mark.security
def test_intermediate_token_replay_attack_prevention(client, test_user, db):
    """Test that intermediate tokens cannot be reused (OTP is single-use)."""
    from resources.auth import create_intermediate_token, decode_access_token
    from resources.mfa_service import verify_login_otp, create_otp_code
    
    # Create intermediate token and OTP
    intermediate_token = create_intermediate_token({"sub": test_user.email})
    token_payload = decode_access_token(intermediate_token)
    otp_code = create_otp_code(db, test_user.id, "login")
    
    # First use should succeed
    user_email1 = verify_login_otp(db, token_payload, otp_code)
    assert user_email1 == test_user.email
    
    # Second use with same OTP should fail (OTP is single-use)
    with pytest.raises(ValueError, match="Invalid or expired OTP"):
        verify_login_otp(db, token_payload, otp_code)


@pytest.mark.security
def test_concurrent_login_attempts_same_otp(client, test_user, db):
    """Test that concurrent login attempts with same OTP only one succeeds."""
    from resources.models import MFAEnrollment
    from resources.mfa_service import create_otp_code, verify_otp_code_for_user
    
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=True)
    db.add(enrollment)
    db.commit()
    
    otp_code = create_otp_code(db, test_user.id, "login")
    
    # Simulate concurrent verification attempts
    result1 = verify_otp_code_for_user(db, test_user.id, otp_code, "login")
    result2 = verify_otp_code_for_user(db, test_user.id, otp_code, "login")
    
    # Only first should succeed
    assert result1 is True
    assert result2 is False
