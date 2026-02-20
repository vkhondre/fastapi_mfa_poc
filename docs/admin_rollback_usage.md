# Administrative MFA Rollback Usage Guide

## Overview

The administrative MFA rollback mechanism allows administrators to disable MFA for users in emergency situations (e.g., critical bugs preventing login). This is a **code-based function** that is **NOT exposed via API** for security reasons.

## Function: `disable_mfa_for_user`

**Location**: `resources/admin_rollback.py`

**Signature**:
```python
def disable_mfa_for_user(db: Session, user_id: int) -> bool
```

**Parameters**:
- `db`: SQLAlchemy database session
- `user_id`: ID of the user to disable MFA for

**Returns**:
- `True`: MFA was successfully disabled
- `False`: User not found (should not happen in normal cases)

## Usage Examples

### Example 1: Python Shell / Interactive Session

```python
from resources.database import SessionLocal
from resources.admin_rollback import disable_mfa_for_user

# Create database session
db = SessionLocal()

try:
    # Disable MFA for user with ID 123
    user_id = 123
    result = disable_mfa_for_user(db, user_id)
    
    if result:
        db.commit()
        print(f"MFA disabled successfully for user_id={user_id}")
    else:
        print(f"Failed to disable MFA for user_id={user_id}")
        db.rollback()
finally:
    db.close()
```

### Example 2: Administrative Script

```python
#!/usr/bin/env python3
"""
Emergency MFA rollback script.
Usage: python rollback_mfa.py <user_id>
"""
import sys
from resources.database import SessionLocal
from resources.admin_rollback import disable_mfa_for_user

def main():
    if len(sys.argv) != 2:
        print("Usage: python rollback_mfa.py <user_id>")
        sys.exit(1)
    
    try:
        user_id = int(sys.argv[1])
    except ValueError:
        print("Error: user_id must be an integer")
        sys.exit(1)
    
    db = SessionLocal()
    try:
        result = disable_mfa_for_user(db, user_id)
        if result:
            db.commit()
            print(f"✓ MFA disabled successfully for user_id={user_id}")
        else:
            print(f"✗ Failed to disable MFA for user_id={user_id}")
            db.rollback()
    except Exception as e:
        print(f"✗ Error: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    main()
```

### Example 3: Disable MFA for User by Email

```python
from resources.database import SessionLocal
from resources.models import User
from resources.admin_rollback import disable_mfa_for_user

db = SessionLocal()
try:
    # Find user by email
    user_email = "user@example.com"
    user = db.query(User).filter(User.email == user_email).first()
    
    if not user:
        print(f"User not found: {user_email}")
    else:
        result = disable_mfa_for_user(db, user.id)
        if result:
            db.commit()
            print(f"MFA disabled for {user_email} (user_id={user.id})")
        else:
            print(f"Failed to disable MFA for {user_email}")
            db.rollback()
finally:
    db.close()
```

## Security Considerations

1. **Code-Based Only**: This function is NOT exposed via API endpoints. It must be called directly from code.

2. **Logging**: All rollback actions are logged with:
   - User ID
   - Timestamp
   - Previous MFA status

3. **Audit Trail**: The `enrolled_at` timestamp is preserved when MFA is disabled, maintaining an audit trail.

4. **Access Control**: Ensure that only authorized administrators have access to execute this code.

## Verification

After disabling MFA, verify that the user can log in:

```python
# Check enrollment status
enrollment = db.query(MFAEnrollment).filter(MFAEnrollment.user_id == user_id).first()
if enrollment:
    print(f"MFA enabled: {enrollment.enabled}")
    print(f"Enrolled at: {enrollment.enrolled_at}")
```

## Re-enabling MFA

Users can re-enable MFA through the normal flow:
1. POST `/mfa/enable` (authenticated)
2. POST `/mfa/verify-setup` with OTP code

The rollback function only disables MFA - it does not prevent users from re-enabling it.
