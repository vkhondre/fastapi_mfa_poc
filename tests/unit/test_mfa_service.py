"""
Unit tests for MFA service functions.
Tests OTP generation, hashing, and core service functions.
"""
import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from resources.database import Base
from resources.models import User, MFAEnrollment, OTPCode
from resources.mfa_service import (
    generate_otp_code,
    hash_otp_code,
    verify_otp_code,
    create_otp_code,
    verify_otp_code_for_user,
    enable_mfa_setup,
    complete_mfa_setup
)

# Test database setup
TEST_DATABASE_URL = "sqlite:///./test_mfa.db"
test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db():
    """Create a fresh database for each test."""
    Base.metadata.create_all(bind=test_engine)
    session = TestSessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def test_user(db):
    """Create a test user."""
    user = User(email="test@example.com", hashed_password="hashed_password")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.mark.unit
def test_generate_otp_code():
    """Test that OTP code generation returns 6-digit numeric string."""
    otp = generate_otp_code()
    
    assert len(otp) == 6
    assert otp.isdigit()
    assert 100000 <= int(otp) <= 999999


@pytest.mark.unit
def test_generate_otp_code_cryptographically_secure():
    """Test that OTP codes are cryptographically secure (different each time)."""
    otps = [generate_otp_code() for _ in range(100)]
    
    # All OTPs should be unique (very high probability)
    assert len(set(otps)) > 95  # Allow for small chance of collision


@pytest.mark.unit
def test_hash_otp_code():
    """Test that OTP code hashing works correctly."""
    otp = "123456"
    hashed = hash_otp_code(otp)
    
    assert hashed != otp
    assert len(hashed) > 0
    assert isinstance(hashed, str)


@pytest.mark.unit
def test_verify_otp_code():
    """Test that OTP code verification works correctly."""
    otp = "123456"
    hashed = hash_otp_code(otp)
    
    assert verify_otp_code(otp, hashed) is True
    assert verify_otp_code("000000", hashed) is False


@pytest.mark.unit
def test_create_otp_code(db, test_user):
    """Test creating an OTP code in the database."""
    otp_code = create_otp_code(db, test_user.id, "setup")
    
    assert len(otp_code) == 6
    assert otp_code.isdigit()
    
    # Verify OTP record was created
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    assert otp_record is not None
    assert otp_record.purpose == "setup"
    assert otp_record.expires_at > datetime.utcnow()
    assert otp_record.attempts == 0
    assert otp_record.invalidated is False


@pytest.mark.unit
def test_create_otp_code_invalidates_old_codes(db, test_user):
    """Test that creating a new OTP code invalidates old codes."""
    # Create first OTP
    otp1 = create_otp_code(db, test_user.id, "setup")
    record1 = db.query(OTPCode).filter(OTPCode.code_hash == hash_otp_code(otp1)).first()
    
    # Create second OTP
    otp2 = create_otp_code(db, test_user.id, "setup")
    
    # First OTP should be invalidated
    db.refresh(record1)
    assert record1.invalidated is True
    
    # Second OTP should be valid
    record2 = db.query(OTPCode).filter(OTPCode.code_hash == hash_otp_code(otp2)).first()
    assert record2.invalidated is False


@pytest.mark.unit
def test_verify_otp_code_for_user_valid(db, test_user):
    """Test verifying a valid OTP code."""
    otp_code = create_otp_code(db, test_user.id, "setup")
    
    result = verify_otp_code_for_user(db, test_user.id, otp_code, "setup")
    
    assert result is True
    
    # OTP should be marked as used
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    assert otp_record.used_at is not None
    assert otp_record.invalidated is True


@pytest.mark.unit
def test_verify_otp_code_for_user_invalid(db, test_user):
    """Test verifying an invalid OTP code."""
    create_otp_code(db, test_user.id, "setup")
    
    result = verify_otp_code_for_user(db, test_user.id, "000000", "setup")
    
    assert result is False
    
    # Attempts should be incremented
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    assert otp_record.attempts == 1


@pytest.mark.unit
def test_verify_otp_code_for_user_exceeds_attempts(db, test_user):
    """Test that OTP is invalidated after max attempts."""
    create_otp_code(db, test_user.id, "setup")
    
    # Try wrong code 3 times
    for _ in range(3):
        verify_otp_code_for_user(db, test_user.id, "000000", "setup")
    
    # OTP should be invalidated
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    assert otp_record.invalidated is True
    assert otp_record.attempts == 3


@pytest.mark.unit
def test_verify_otp_code_for_user_expired(db, test_user):
    """Test that expired OTP codes cannot be verified."""
    # Create OTP and manually set expiration to past
    otp_code = create_otp_code(db, test_user.id, "setup")
    otp_record = db.query(OTPCode).filter(OTPCode.user_id == test_user.id).first()
    otp_record.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    
    result = verify_otp_code_for_user(db, test_user.id, otp_code, "setup")
    
    assert result is False
