# Data Model: Email OTP Multi-Factor Authentication

**Feature**: Email OTP MFA  
**Date**: 2026-02-09

## Entities

### MFA Enrollment

Represents a user's MFA configuration and enrollment status.

**Table Name**: `mfa_enrollments`

**Fields**:
- `id` (Integer, Primary Key, Auto-increment) - Unique identifier
- `user_id` (Integer, Foreign Key → users.id, Unique, Not Null) - Reference to user
- `mfa_method` (String, Not Null, Default: "email_otp") - MFA method type (currently only "email_otp")
- `enabled` (Boolean, Not Null, Default: False) - Whether MFA is enabled for this user
- `enrolled_at` (DateTime, Nullable) - Timestamp when MFA was successfully enabled
- `created_at` (DateTime, Not Null, Default: current_timestamp) - Record creation timestamp
- `updated_at` (DateTime, Not Null, Default: current_timestamp, On Update: current_timestamp) - Last update timestamp

**Relationships**:
- One-to-one with `users` table (via `user_id` foreign key)
- One-to-many with `otp_codes` table (via `user_id`)

**Constraints**:
- `user_id` must be unique (one MFA enrollment per user)
- `enabled` can only be True if `enrolled_at` is not null
- `mfa_method` must be "email_otp" (extensible for future methods)

**Indexes**:
- Primary key on `id`
- Unique index on `user_id`
- Index on `enabled` for querying users with MFA enabled

**State Transitions**:
1. **Initial State**: `enabled=False`, `enrolled_at=None` (user has not enrolled)
2. **Enrollment Pending**: `enabled=False`, `enrolled_at=None` (user requested enrollment, OTP sent)
3. **Enrolled**: `enabled=True`, `enrolled_at=<timestamp>` (user verified OTP, MFA enabled)
4. **Disabled (Rollback)**: `enabled=False`, `enrolled_at=<previous_timestamp>` (administrative rollback)

### OTP Code

Represents a one-time password code for MFA verification.

**Table Name**: `otp_codes`

**Fields**:
- `id` (Integer, Primary Key, Auto-increment) - Unique identifier
- `user_id` (Integer, Foreign Key → users.id, Not Null) - Reference to user
- `code_hash` (String, Not Null) - Hashed 6-digit OTP code (encrypted at rest)
- `purpose` (String, Not Null) - Purpose: "setup" or "login"
- `generated_at` (DateTime, Not Null, Default: current_timestamp) - When code was generated
- `expires_at` (DateTime, Not Null) - When code expires (5 minutes after generation)
- `used_at` (DateTime, Nullable) - When code was successfully used (null if unused)
- `attempts` (Integer, Not Null, Default: 0) - Number of verification attempts
- `max_attempts` (Integer, Not Null, Default: 3) - Maximum allowed attempts before invalidation
- `invalidated` (Boolean, Not Null, Default: False) - Whether code has been invalidated (used, expired, or exceeded attempts)

**Relationships**:
- Many-to-one with `users` table (via `user_id` foreign key)
- Many-to-one with `mfa_enrollments` table (via `user_id`)

**Constraints**:
- `expires_at` must be exactly 5 minutes after `generated_at`
- `attempts` cannot exceed `max_attempts`
- `used_at` can only be set if `invalidated=False` and `attempts < max_attempts`
- `purpose` must be either "setup" or "login"

**Indexes**:
- Primary key on `id`
- Index on `user_id` for querying user's OTP codes
- Index on `expires_at` for cleanup of expired codes
- Index on `(user_id, purpose, invalidated)` for active code lookups

**State Transitions**:
1. **Generated**: `invalidated=False`, `used_at=None`, `attempts=0` (code created)
2. **Attempted**: `invalidated=False`, `attempts>0` (user tried to verify)
3. **Used**: `invalidated=True`, `used_at=<timestamp>` (successful verification)
4. **Expired**: `invalidated=True`, `expires_at < now()` (time expired)
5. **Exceeded Attempts**: `invalidated=True`, `attempts >= max_attempts` (too many failed attempts)
6. **Invalidated (Resend)**: `invalidated=True` (new code requested, old one invalidated)

**Validation Rules**:
- Code must be 6-digit numeric (100000-999999)
- Code must be hashed using Argon2 before storage (similar to password hashing)
- Only one active OTP code per user per purpose at a time (new code invalidates old)
- Code expires exactly 5 minutes after generation

## Relationships Diagram

```
users (existing)
  │
  ├─── 1:1 ───> mfa_enrollments
  │               │
  │               └─── user_id (FK)
  │
  └─── 1:many ───> otp_codes
                      │
                      └─── user_id (FK)
```

## Data Lifecycle

### MFA Enrollment Flow

1. User requests MFA setup → Create/update `mfa_enrollments` record with `enabled=False`
2. Generate OTP code → Create `otp_codes` record with `purpose="setup"`
3. User verifies OTP → Update `mfa_enrollments` to `enabled=True`, `enrolled_at=<now>`
4. Mark OTP as used → Update `otp_codes` to `used_at=<now>`, `invalidated=True`

### Login with MFA Flow

1. User authenticates with password → Check `mfa_enrollments.enabled=True`
2. Generate OTP code → Create `otp_codes` record with `purpose="login"`
3. User verifies OTP → Mark OTP as used, issue final access token
4. Cleanup → Invalidate old OTP codes for the user

### OTP Code Cleanup

- Expired codes: `expires_at < now()` → Can be soft-deleted or archived
- Used codes: `used_at IS NOT NULL` → Can be soft-deleted after retention period
- Invalidated codes: `invalidated=True` → Can be cleaned up periodically

## Security Considerations

- `code_hash` must be encrypted at rest (per SEC-002)
- OTP codes never exposed in API responses (per SEC-002)
- Failed verification attempts tracked in `attempts` field (per SEC-009)
- Rate limiting tracked separately (not in database, in-memory or Redis)
- Administrative rollback updates `mfa_enrollments.enabled=False` (per FR-008)

## Migration Notes

- New tables: `mfa_enrollments`, `otp_codes`
- No modifications to existing `users` table (per FR-013)
- Foreign key constraints ensure referential integrity
- Indexes added for performance on common queries
