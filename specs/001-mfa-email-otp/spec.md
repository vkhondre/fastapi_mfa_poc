# Feature Specification: Email OTP Multi-Factor Authentication

**Feature Branch**: `001-mfa-email-otp`  
**Created**: 2026-02-09  
**Status**: Draft  
**Input**: User description: "I want to add new module MFA, with touching authentication code, add MFA selection option OTP on Registered email, opt should expire in 5mins"

## Clarifications

### Session 2026-02-09

- Q: What format and length should OTP codes use? → A: 6-digit numeric (e.g., "123456")
- Q: What rate limiting should apply to OTP code requests? → A: 3 requests per 15 minutes
- Q: How many verification attempts should be allowed per OTP code? → A: 3 attempts per OTP code
- Q: How should the login flow work when MFA is enabled? → A: Two-step flow: Password endpoint returns intermediate token/session, then separate MFA verification endpoint completes login
- Q: Should disabling MFA require password confirmation? → A: Users cannot disable MFA themselves. System must provide code-based rollback mechanism for emergency administrative disable if something goes wrong

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Enable Email OTP MFA (Priority: P1)

A registered user wants to enable email OTP as their multi-factor authentication method to enhance account security. The user initiates MFA setup, selects email OTP as their preferred method, receives an OTP code via email, and successfully enables MFA on their account.

**Why this priority**: This is the foundational user story that enables the MFA feature. Without the ability to enable MFA, users cannot use the security enhancement. This must work before users can authenticate with MFA.

**Independent Test**: Can be fully tested by having a registered user enable MFA via email OTP. The test verifies that the user receives an OTP code, can enter it to complete setup, and MFA is successfully enabled on their account. This delivers the core value of allowing users to secure their accounts with MFA.

**Acceptance Scenarios**:

1. **Given** a user is registered and logged in, **When** the user requests to enable MFA with email OTP, **Then** the system sends an OTP code to the user's registered email address
2. **Given** a user has requested MFA setup and received an OTP code, **When** the user enters the correct OTP code within 5 minutes, **Then** MFA is successfully enabled for the user's account
3. **Given** a user has requested MFA setup, **When** the user enters an incorrect OTP code, **Then** the system rejects the code and allows the user to retry
4. **Given** a user has requested MFA setup, **When** the user enters an expired OTP code (older than 5 minutes), **Then** the system rejects the code and indicates it has expired

---

### User Story 2 - Login with Email OTP MFA (Priority: P1)

A user with MFA enabled wants to log in to their account. The user provides their email and password, successfully authenticates with password and receives an intermediate token, then receives an OTP code via email, enters it via a separate MFA verification endpoint, and receives the final access token to complete the login process.

**Why this priority**: This is the primary use case for MFA - securing the login process. Users who enable MFA must be able to use it during login. This story is equally critical as enabling MFA because without it, users with MFA enabled would be unable to access their accounts.

**Independent Test**: Can be fully tested by having a user with MFA enabled attempt to log in. The test verifies that after successful password authentication, the user receives an intermediate token and an OTP code, can enter the OTP via the MFA verification endpoint to complete login, and receives the final access token. This delivers the security value of requiring a second factor for authentication.

**Acceptance Scenarios**:

1. **Given** a user has MFA enabled with email OTP, **When** the user provides correct email and password, **Then** the system validates the password, sends an OTP code to the user's registered email address, and returns an intermediate token/session (not a final access token)
2. **Given** a user has received an OTP code during login and has an intermediate token, **When** the user enters the correct OTP code within 5 minutes via the MFA verification endpoint, **Then** the system completes authentication and returns the final access token
3. **Given** a user has received an OTP code during login, **When** the user enters an incorrect OTP code, **Then** the system rejects the code and allows the user to retry
4. **Given** a user has received an OTP code during login, **When** the user enters an expired OTP code (older than 5 minutes), **Then** the system rejects the code and indicates it has expired

---

### User Story 3 - Resend OTP Code (Priority: P2)

A user who has requested an OTP code (either during MFA setup or login) but hasn't received it or it has expired wants to request a new OTP code. The user requests a new OTP, and the system sends a fresh code with a new 5-minute expiration.

**Why this priority**: This improves user experience by allowing users to recover from email delivery issues or expired codes. While not critical for the core MFA functionality, it significantly reduces user frustration and support burden.

**Independent Test**: Can be fully tested by having a user request an OTP code, then request a new one. The test verifies that a new code is sent, the old code is invalidated, and the new code has a fresh 5-minute expiration. This delivers value by ensuring users can always complete MFA setup or login even if they encounter issues with the first OTP.

**Acceptance Scenarios**:

1. **Given** a user has requested an OTP code (during setup or login), **When** the user requests a new OTP code, **Then** the system sends a new OTP code to the user's registered email address
2. **Given** a user has requested a new OTP code, **When** the user attempts to use the old OTP code, **Then** the system rejects the old code as invalid
3. **Given** a user has requested a new OTP code, **When** the user enters the new OTP code within 5 minutes, **Then** the system accepts the code and proceeds with the authentication flow

---

### User Story 4 - Administrative MFA Rollback (Priority: P3)

In emergency situations where critical bugs prevent users from logging in with MFA, administrators need a code-based mechanism to disable MFA for affected users. This rollback capability allows recovery from system failures while maintaining security by preventing user-initiated disable.

**Why this priority**: This is a safety mechanism for critical failures. While not part of normal user flows, it's essential for operational recovery. Lower priority than core MFA functionality but important for system reliability.

**Independent Test**: Can be fully tested by having an administrator use the code-based rollback mechanism to disable MFA for a user. The test verifies that MFA is disabled, the user can log in without MFA, and the administrative action is logged. This delivers value by providing a recovery path for critical system failures.

**Acceptance Scenarios**:

1. **Given** a user has MFA enabled and a critical bug prevents login, **When** an administrator uses the code-based rollback mechanism to disable MFA for the user, **Then** MFA is disabled for the user's account
2. **Given** MFA has been disabled via rollback mechanism, **When** the user logs in, **Then** the system does not require MFA verification and completes login with password only
3. **Given** an administrator uses the rollback mechanism, **When** the system processes the disable request, **Then** the system logs the administrative security event

---

### Edge Cases

- What happens when a user requests multiple OTP codes in quick succession? (Rate limiting prevents abuse: maximum 3 requests per 15-minute window, additional requests are rejected with appropriate error message)
- How does the system handle email delivery failures? (User should be notified and able to retry)
- What happens if a user tries to enable MFA when they already have it enabled? (System should indicate MFA is already enabled)
- What happens if a user tries to disable MFA? (System should reject the request as users cannot disable MFA themselves)
- What happens if a critical bug prevents MFA login? (Administrative rollback mechanism should be available to disable MFA via code)
- How does the system handle concurrent login attempts with the same OTP code? (Only one should succeed, others should be rejected)
- What happens when a user's email address changes after MFA is enabled? (MFA should remain enabled and use the new email address)
- How does the system handle OTP codes that are exactly 5 minutes old? (Should be rejected as expired)
- What happens when a user exceeds 3 failed verification attempts for an OTP code? (OTP code should be invalidated, user must request a new code)

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST allow registered users to enable email OTP as their MFA method
- **FR-002**: System MUST send OTP codes to the user's registered email address when requested
- **FR-003**: System MUST generate unique 6-digit numeric OTP codes (e.g., "123456") that are cryptographically secure
- **FR-004**: System MUST enforce a 5-minute expiration time for all OTP codes
- **FR-005**: System MUST require MFA verification after successful password authentication when MFA is enabled for a user. The existing password login endpoint MUST return an intermediate token/session when MFA is enabled, and a separate MFA verification endpoint MUST complete the login by accepting the OTP and returning the final access token
- **FR-006**: System MUST allow users to resend OTP codes if they haven't received them or they have expired
- **FR-007**: System MUST invalidate old OTP codes when a new one is requested
- **FR-008**: System MUST NOT allow users to disable MFA on their account through the API. System MUST provide a code-based administrative rollback mechanism to disable MFA for emergency situations (e.g., critical bugs preventing login)
- **FR-009**: System MUST prevent users from logging in without MFA verification when MFA is enabled
- **FR-010**: System MUST store MFA enrollment status for each user
- **FR-011**: System MUST track OTP code generation, expiration, and usage
- **FR-012**: System MUST allow users to retry OTP entry if they enter an incorrect code (maximum 3 verification attempts per OTP code before it is invalidated)
- **FR-013**: System MUST not modify existing password authentication endpoints, models, or security functions

### Security Requirements *(mandatory for authentication/authorization features)*

*Per Constitution Principles I, II, V, and VI:*

- **SEC-001**: All MFA endpoints MUST implement rate limiting to prevent abuse (maximum 3 OTP requests per user per 15-minute window)
- **SEC-002**: OTP codes MUST be stored securely (encrypted at rest) and never exposed in API responses
- **SEC-003**: MFA-related errors MUST NOT expose system internals or enable user enumeration
- **SEC-004**: Security events (MFA setup, OTP generation, MFA verification, administrative MFA disable) MUST be logged
- **SEC-011**: System MUST reject user-initiated MFA disable requests and log such attempts as security events
- **SEC-012**: Administrative rollback mechanism for MFA disable MUST be code-based (not exposed via API) and MUST log all administrative actions
- **SEC-005**: OTP codes MUST be cryptographically secure random values
- **SEC-006**: All input for MFA endpoints MUST be validated to prevent injection attacks
- **SEC-007**: Email sending credentials MUST be managed via environment variables (never hardcoded)
- **SEC-008**: OTP codes MUST be single-use (invalidated after successful use or after 3 failed verification attempts)
- **SEC-009**: Failed MFA verification attempts MUST be logged for security monitoring
- **SEC-010**: System MUST prevent replay attacks by ensuring OTP codes cannot be reused

### Key Entities *(include if feature involves data)*

- **MFA Enrollment**: Represents a user's MFA configuration, including enrollment status (enabled/disabled), MFA method (email OTP), and enrollment timestamp
- **OTP Code**: Represents a one-time password code, including the 6-digit numeric code value, associated user, purpose (setup/login), generation timestamp, expiration timestamp, and usage status (used/unused)
- **User**: Existing entity that will have a relationship to MFA Enrollment (one-to-one)

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users can enable email OTP MFA in under 2 minutes from initiation to completion
- **SC-002**: Users receive OTP codes via email within 30 seconds of request
- **SC-003**: 95% of users successfully complete MFA setup on their first attempt
- **SC-004**: Users can complete login with MFA (password + OTP) in under 3 minutes
- **SC-005**: System handles 1000 concurrent MFA verification requests without degradation
- **SC-006**: OTP codes expire exactly 5 minutes after generation (within 1 second tolerance)
- **SC-007**: 99.9% of OTP codes are delivered successfully to user email addresses
- **SC-008**: Failed MFA verification attempts are logged within 1 second of occurrence
