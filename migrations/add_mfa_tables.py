"""
Database migration script to add MFA tables.
Run this script to create mfa_enrollments and otp_codes tables.

Usage:
    python migrations/add_mfa_tables.py
"""
from sqlalchemy import create_engine, text
from resources.database import Base, DATABASE_URL
from resources.models import MFAEnrollment, OTPCode

def run_migration():
    """Create MFA-related tables in the database."""
    engine = create_engine(DATABASE_URL)
    
    # Create tables
    Base.metadata.create_all(bind=engine, tables=[MFAEnrollment.__table__, OTPCode.__table__])
    
    # Create indexes explicitly (if not created by SQLAlchemy)
    with engine.connect() as conn:
        # Index on mfa_enrollments.user_id (should be created by unique constraint, but ensure it exists)
        try:
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_mfa_enrollments_user_id ON mfa_enrollments(user_id)"))
        except Exception:
            pass  # Index might already exist
        
        # Index on mfa_enrollments.enabled
        try:
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_mfa_enrollments_enabled ON mfa_enrollments(enabled)"))
        except Exception:
            pass
        
        # Index on otp_codes.user_id
        try:
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_otp_codes_user_id ON otp_codes(user_id)"))
        except Exception:
            pass
        
        # Index on otp_codes.invalidated
        try:
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_otp_codes_invalidated ON otp_codes(invalidated)"))
        except Exception:
            pass
        
        conn.commit()
    
    print("Migration completed successfully!")
    print("Created tables: mfa_enrollments, otp_codes")

if __name__ == "__main__":
    run_migration()
