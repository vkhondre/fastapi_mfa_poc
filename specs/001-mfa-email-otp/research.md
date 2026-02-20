# Research: Email OTP Multi-Factor Authentication

**Feature**: Email OTP MFA  
**Date**: 2026-02-09  
**Purpose**: Resolve technical decisions and clarify implementation approach

## Email Service/Library Selection

### Decision: Use Python's built-in `smtplib` with environment-based SMTP configuration

**Rationale**:
- Python's `smtplib` is part of the standard library, no additional dependencies
- Provides full control over email sending
- Works with any SMTP server (Gmail, SendGrid, AWS SES, etc.)
- Environment variables can configure SMTP host, port, credentials (aligns with SEC-007)
- Simple integration with existing FastAPI application

**Alternatives Considered**:
- **SendGrid API**: Commercial service with good deliverability, but requires API key and external dependency
- **AWS SES**: Scalable and reliable, but requires AWS account setup and boto3 dependency
- **Mailgun**: Good API, but external service dependency
- **FastAPI-Mail**: Third-party library wrapper, adds dependency but provides async support

**Implementation Approach**:
- Use `smtplib.SMTP` or `smtplib.SMTP_SSL` for email sending
- Configure via environment variables: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`
- Create email service module in `resources/email_service.py`
- Support both plain SMTP and SSL/TLS encrypted connections
- Handle email sending errors gracefully with retry logic

**From Email Address Configuration**:
- **Environment Variable**: `SMTP_FROM_EMAIL` - The email address that will appear as the sender
- **Recommended Format**: System/service email address (e.g., `noreply@yourdomain.com`, `mfa@yourdomain.com`, `security@yourdomain.com`)
- **Requirements**:
  - Must be a valid email address configured on the SMTP server
  - Should be a dedicated system email (not a personal user email)
  - Display name can be included: `"MFA Service" <mfa@yourdomain.com>`
  - Must match the authenticated SMTP user if required by the SMTP server
- **Examples**:
  - `mfa@yourdomain.com` - Dedicated MFA service email
  - `noreply@yourdomain.com` - Generic no-reply system email
  - `security@yourdomain.com` - Security-focused email address
- **Note**: The FROM address is configured per deployment environment via environment variables, allowing different addresses for development, staging, and production

**Email Template**:
- **From**: Value from `SMTP_FROM_EMAIL` environment variable
- **To**: User's registered email address (from `users.email` field)
- **Subject**: "MFA Setup Code" (for setup) or "Login Verification Code" (for login)
- **Body**: Plain text email with:
  - 6-digit OTP code
  - Purpose (setup/login)
  - Expiration time (5 minutes)
  - Security notice about not sharing the code
  - Support contact information (optional)

## Test Framework Setup

### Decision: Use pytest with FastAPI TestClient

**Rationale**:
- `pytest` is the standard Python testing framework
- FastAPI provides `TestClient` for API endpoint testing
- Supports async testing with `pytest-asyncio` if needed
- Good integration with coverage tools (`pytest-cov`)
- Widely used in Python/FastAPI projects

**Test Structure**:
- Unit tests: `tests/unit/` - Test individual functions (OTP generation, validation, email service)
- Integration tests: `tests/integration/` - Test API endpoints with database
- Security tests: `tests/security/` - Test rate limiting, brute force protection, input validation

**Test Coverage Requirements**:
- >90% coverage for authentication flows (per Constitution III)
- All MFA endpoints must have integration tests
- Security tests for rate limiting, OTP validation, error handling
- Mock email service in tests to avoid sending actual emails

**Dependencies to Add**:
- `pytest` - Testing framework
- `pytest-cov` - Coverage reporting
- `httpx` - Already included with FastAPI TestClient

## OTP Code Generation

### Decision: Use `secrets` module for cryptographically secure random generation

**Rationale**:
- Python's `secrets` module provides cryptographically strong random numbers
- `secrets.randbelow()` or `secrets.choice()` for generating 6-digit codes
- More secure than `random` module (which is predictable)
- Part of standard library, no dependencies

**Implementation**:
- Generate 6-digit numeric code: `secrets.randbelow(900000) + 100000` (ensures 6 digits, 100000-999999)
- Store hashed version in database (similar to password hashing)
- Use Argon2 or bcrypt for OTP code hashing before storage
- Compare hashed values during verification

## Rate Limiting Implementation

### Decision: Use in-memory storage with time-window tracking (simple approach) or Redis (if available)

**Rationale**:
- For MVP: In-memory dictionary with timestamps per user
- For production: Consider Redis for distributed rate limiting
- Track OTP requests per user with 15-minute sliding window
- Store request timestamps, count requests in window

**Implementation Approach**:
- Create rate limiter utility in `resources/rate_limiter.py`
- Use dictionary: `{user_id: [timestamp1, timestamp2, ...]}`
- Clean up old timestamps outside 15-minute window
- Return 429 Too Many Requests when limit exceeded

## Intermediate Token for Two-Step Login

### Decision: Use JWT tokens with short expiration (5-10 minutes) for intermediate tokens

**Rationale**:
- Reuse existing JWT infrastructure (`python-jose`)
- Intermediate token contains: user email, MFA pending flag, expiration
- Separate from final access token
- Short expiration reduces security risk if intercepted

**Implementation**:
- Create `create_intermediate_token()` function in `resources/auth.py` (new function, doesn't modify existing)
- Token payload: `{"sub": email, "mfa_pending": true, "exp": timestamp}`
- MFA verification endpoint validates intermediate token before accepting OTP
- After OTP verification, issue final access token (existing `create_access_token`)

## Database Schema Design

### Decision: Two new tables with foreign key to users table

**Rationale**:
- `mfa_enrollments` table: One row per user, tracks MFA status
- `otp_codes` table: Stores active OTP codes with expiration tracking
- Foreign key relationship to `users` table
- Indexes on user_id, expiration timestamp for performance

**Migration Strategy**:
- Use Alembic for database migrations (if available) or manual SQL
- Add tables without modifying existing `users` table
- Support rollback if needed

## Email Delivery Failure Handling

### Decision: Log failures and allow user to resend, but don't block login flow

**Rationale**:
- Email delivery can fail due to network issues, spam filters, etc.
- User should be able to request new OTP code (FR-006)
- Log email failures for monitoring
- Don't expose email delivery failures to user (security - SEC-003)

**Implementation**:
- Catch SMTP exceptions in email service
- Log error with user context (but not sensitive details)
- Return generic success message to user (prevents enumeration)
- Allow resend functionality to retry

## Administrative Rollback Mechanism

### Decision: Create Python script/function accessible only via direct code execution

**Rationale**:
- Not exposed via API (per FR-008, SEC-012)
- Can be run by administrators with database access
- Simple function: `disable_mfa_for_user(user_id: int)`
- Logs all administrative actions

**Implementation**:
- Create `resources/admin_rollback.py` with `disable_mfa_for_user()` function
- Can be imported and called from Python shell or separate admin script
- Logs action with timestamp, user_id, admin identifier
- Updates `mfa_enrollments` table to set status to disabled
