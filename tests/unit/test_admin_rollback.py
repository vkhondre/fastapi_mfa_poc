"""
Unit tests for administrative MFA rollback function.
Tests the code-based rollback mechanism for disabling MFA.
"""
import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from resources.database import Base
from resources.models import User, MFAEnrollment
from resources.admin_rollback import disable_mfa_for_user

# Test database setup
TEST_DATABASE_URL = "sqlite:///./test_admin_rollback.db"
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
def test_disable_mfa_for_user_success(db, test_user):
    """Test successfully disabling MFA for a user."""
    # Create enrollment with MFA enabled
    enrollment = MFAEnrollment(
        user_id=test_user.id,
        enabled=True,
        enrolled_at=datetime.utcnow()
    )
    db.add(enrollment)
    db.commit()
    
    # Disable MFA
    result = disable_mfa_for_user(db, test_user.id)
    
    assert result is True
    
    # Verify MFA is disabled
    db.refresh(enrollment)
    assert enrollment.enabled is False
    assert enrollment.enrolled_at is not None  # Should preserve enrollment timestamp


@pytest.mark.unit
def test_disable_mfa_for_user_not_enabled(db, test_user):
    """Test disabling MFA for a user who doesn't have MFA enabled."""
    # Create enrollment with MFA disabled
    enrollment = MFAEnrollment(user_id=test_user.id, enabled=False)
    db.add(enrollment)
    db.commit()
    
    # Disable MFA (should still work, just no change)
    result = disable_mfa_for_user(db, test_user.id)
    
    assert result is True
    
    # Verify MFA is still disabled
    db.refresh(enrollment)
    assert enrollment.enabled is False


@pytest.mark.unit
def test_disable_mfa_for_user_no_enrollment(db, test_user):
    """Test disabling MFA for a user with no enrollment record."""
    # No enrollment record exists
    
    # Disable MFA (should create enrollment record with enabled=False)
    result = disable_mfa_for_user(db, test_user.id)
    
    assert result is True
    
    # Verify enrollment record was created
    enrollment = db.query(MFAEnrollment).filter(MFAEnrollment.user_id == test_user.id).first()
    assert enrollment is not None
    assert enrollment.enabled is False


@pytest.mark.unit
def test_disable_mfa_for_user_nonexistent_user(db):
    """Test disabling MFA for a non-existent user."""
    # Try to disable MFA for user that doesn't exist
    result = disable_mfa_for_user(db, 99999)
    
    # Should return False or raise an error
    assert result is False or result is None
