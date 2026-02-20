from resources.database import engine, Base
from resources.models import User, MFAEnrollment, OTPCode

# Create tables in the SQLite database
Base.metadata.create_all(bind=engine)

print("Tables created successfully")
print("Created tables: users, mfa_enrollments, otp_codes")