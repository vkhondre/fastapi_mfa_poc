"""
Administrative MFA rollback functionality.
Code-based mechanism for disabling MFA for users in emergency situations.

This is NOT exposed via API - it must be called directly from code.
"""
import logging
from sqlalchemy.orm import Session
from resources.models import MFAEnrollment

logger = logging.getLogger(__name__)

def disable_mfa_for_user(db: Session, user_id: int) -> bool:
    """
    Disable MFA for a specific user (administrative rollback).
    
    This function is code-based and NOT exposed via API.
    It should be called directly from administrative scripts or Python shell.
    
    Args:
        db: Database session
        user_id: User ID to disable MFA for
    
    Returns:
        True if MFA was successfully disabled, False if user not found
    
    Example usage:
        from resources.database import SessionLocal
        from resources.admin_rollback import disable_mfa_for_user
        
        db = SessionLocal()
        try:
            result = disable_mfa_for_user(db, user_id=123)
            if result:
                db.commit()
                print("MFA disabled successfully")
            else:
                print("User not found")
        finally:
            db.close()
    """
    # Get or create enrollment record
    enrollment = db.query(MFAEnrollment).filter(MFAEnrollment.user_id == user_id).first()
    
    if not enrollment:
        # User doesn't have enrollment record - create one with MFA disabled
        enrollment = MFAEnrollment(user_id=user_id, enabled=False)
        db.add(enrollment)
        logger.info(f"Administrative MFA rollback: Created enrollment record with MFA disabled for user_id={user_id}")
    else:
        # Disable MFA (preserve enrolled_at timestamp)
        if enrollment.enabled:
            enrollment.enabled = False
            logger.info(f"Administrative MFA rollback: Disabled MFA for user_id={user_id} (previously enabled at {enrollment.enrolled_at})")
        else:
            logger.info(f"Administrative MFA rollback: MFA already disabled for user_id={user_id}")
    
    db.commit()
    return True
