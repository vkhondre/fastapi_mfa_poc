# Implementation Plan: Email OTP Multi-Factor Authentication

**Branch**: `001-mfa-email-otp` | **Date**: 2026-02-09 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-mfa-email-otp/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/commands/plan.md` for the execution workflow.

## Summary

Add email OTP (One-Time Password) Multi-Factor Authentication (MFA) to the existing login system. The implementation will add MFA as an additional security layer without modifying existing password authentication code. Users can enable email OTP MFA, which requires them to enter a 6-digit code sent to their registered email address after successful password authentication. The system uses a two-step login flow: password authentication returns an intermediate token, then a separate MFA verification endpoint completes the login. OTP codes expire in 5 minutes and are rate-limited to prevent abuse.

## Technical Context

<!--
  ACTION REQUIRED: Replace the content in this section with the technical details
  for the project. The structure here is presented in advisory capacity to guide
  the iteration process.
-->

**Language/Version**: Python 3.12.10  
**Primary Dependencies**: FastAPI, SQLAlchemy, Pydantic, python-jose (JWT), passlib (Argon2), smtplib (Python standard library for email)  
**Storage**: SQLite (existing), SQLAlchemy ORM  
**Testing**: pytest with FastAPI TestClient  
**Target Platform**: Linux/Windows server (FastAPI backend)  
**Project Type**: Single project (backend API)  
**Performance Goals**: Handle 1000 concurrent MFA verification requests without degradation (per SC-005), OTP codes delivered within 30 seconds (per SC-002)  
**Constraints**: Must not modify existing password authentication endpoints/models/security functions (FR-013), OTP codes expire in exactly 5 minutes (FR-004), Rate limiting: 3 OTP requests per 15 minutes (SEC-001)  
**Scale/Scope**: Existing user base, new MFA module with 4 new endpoints, 2 new database tables (MFA Enrollment, OTP Code)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Pre-Research Compliance Status

Verify compliance with Login System Constitution principles:

- **I. Security-First Authentication**: ✅ Compliant - OTP codes use cryptographically secure generation (SEC-005), rate limiting implemented (SEC-001), tokens have expiration (FR-004)
- **II. Multi-Factor Authentication**: ✅ Compliant - Email OTP MFA implemented, secure storage required (SEC-002), existing password auth preserved (FR-013). Note: Constitution mentions TOTP as primary, but email OTP is an additional option which is acceptable.
- **III. Test-First Development**: ⚠️ Pending - TDD methodology must be followed during implementation, >90% test coverage required for auth flows
- **IV. API Design Standards**: ✅ Compliant - RESTful endpoints planned, proper status codes, Pydantic validation, no sensitive data in responses (SEC-002, SEC-003)
- **V. Data Security & Privacy**: ✅ Compliant - OTP codes encrypted at rest (SEC-002), environment variables for email credentials (SEC-007), secure connections required
- **VI. Error Handling & Logging**: ✅ Compliant - Security events logged (SEC-004, SEC-009), no sensitive data in logs (SEC-002), generic error messages (SEC-003)

**Gate Status**: ✅ PASS - All principles addressed. Test coverage will be verified during implementation phase.

### Post-Design Compliance

After Phase 1 design completion:

- **I. Security-First Authentication**: ✅ Compliant - OTP generation uses `secrets` module (cryptographically secure), rate limiting specified (3 requests per 15 minutes), token expiration defined (5 minutes for OTP, 5-10 minutes for intermediate tokens)
- **II. Multi-Factor Authentication**: ✅ Compliant - Email OTP implementation designed, secure storage via hashing (Argon2), existing password auth preserved (no modifications to `/login` endpoint logic, only response format changes)
- **III. Test-First Development**: ⚠️ Pending Implementation - Test framework (pytest) selected, test structure defined in research.md, TDD must be followed during implementation
- **IV. API Design Standards**: ✅ Compliant - RESTful endpoints designed (`/mfa/*`), proper HTTP status codes (200, 400, 401, 403, 429), Pydantic validation for all inputs, no sensitive data in responses
- **V. Data Security & Privacy**: ✅ Compliant - OTP codes hashed before storage (similar to passwords), environment variables for SMTP credentials, database encryption at rest required
- **VI. Error Handling & Logging**: ✅ Compliant - Security events defined for logging (MFA setup, OTP generation, verification, failures), generic error messages, no sensitive data in logs

**Gate Status**: ✅ PASS - All design decisions align with constitution principles.

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
main_handler.py              # FastAPI app, existing + new MFA endpoints
resources/
├── __init__.py
├── models.py                # Existing User model + new MFAEnrollment, OTPCode models
├── schema.py                # Existing schemas + new MFA request/response schemas
├── database.py              # Existing database setup (unchanged)
├── auth.py                  # Existing JWT functions + new intermediate token function
├── security.py              # Existing password hashing (unchanged)
├── dependencies.py          # Existing dependencies (unchanged)
├── mfa_service.py           # NEW: OTP generation, validation, email sending
├── email_service.py         # NEW: SMTP email sending functionality
├── rate_limiter.py          # NEW: Rate limiting for OTP requests
└── admin_rollback.py        # NEW: Administrative MFA disable function

tests/                       # NEW: Test directory structure
├── unit/
│   ├── test_mfa_service.py
│   ├── test_email_service.py
│   └── test_rate_limiter.py
├── integration/
│   ├── test_mfa_endpoints.py
│   └── test_login_flow.py
└── security/
    ├── test_rate_limiting.py
    └── test_otp_validation.py
```

**Structure Decision**: Single project structure. Code will be added to existing `resources/` directory:
- New models in `resources/models.py` (MFAEnrollment, OTPCode)
- New schemas in `resources/schema.py` (MFA request/response models)
- New MFA service in `resources/mfa_service.py` (OTP generation, validation, email sending)
- New MFA endpoints in `main_handler.py` (MFA setup, verification, resend)
- New database migration for MFA tables

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

No violations - all design decisions align with constitution principles.

## Phase Completion Summary

### Phase 0: Research ✅ Complete

**Artifacts Generated**:
- `research.md` - Technical decisions and implementation approach

**Key Decisions**:
- Email service: Python `smtplib` (standard library)
- Test framework: pytest with FastAPI TestClient
- OTP generation: `secrets` module for cryptographically secure codes
- Rate limiting: In-memory tracking with 15-minute sliding window
- Intermediate tokens: JWT with short expiration (5-10 minutes)
- Database: Two new tables (mfa_enrollments, otp_codes) with foreign keys
- Administrative rollback: Code-based function (not API endpoint)

### Phase 1: Design & Contracts ✅ Complete

**Artifacts Generated**:
- `data-model.md` - Entity definitions, relationships, state transitions
- `contracts/mfa-endpoints.yaml` - OpenAPI specification for MFA endpoints
- `quickstart.md` - Developer guide and testing walkthrough

**Key Design Elements**:
- **Data Model**: Two new tables (MFAEnrollment, OTPCode) with proper relationships
- **API Contracts**: 4 new endpoints (`/mfa/enable`, `/mfa/verify-setup`, `/mfa/verify-login`, `/mfa/resend-otp`) plus modified `/login` endpoint
- **Security**: Rate limiting, OTP hashing, secure storage, comprehensive logging

### Next Steps

**Ready for**: `/speckit.tasks` - Break down implementation into specific tasks

The plan is complete and ready for task breakdown. All technical decisions have been made, data model is defined, and API contracts are specified.
