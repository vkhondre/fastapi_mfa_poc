# Tasks: Email OTP Multi-Factor Authentication

**Input**: Design documents from `/specs/001-mfa-email-otp/`
**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Tests are MANDATORY per Constitution III (TDD required, >90% coverage for auth flows)

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: Code in `resources/`, `main_handler.py` at repository root, `tests/` at repository root

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and test framework setup

- [x] T001 Create test directory structure (tests/unit/, tests/integration/, tests/security/)
- [x] T002 [P] Install pytest and pytest-cov dependencies
- [x] T003 [P] Create pytest configuration file (pytest.ini or pyproject.toml)
- [x] T004 [P] Create .env.example file with SMTP configuration variables (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM_EMAIL)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T005 Create MFAEnrollment model in resources/models.py (id, user_id FK, mfa_method, enabled, enrolled_at, created_at, updated_at)
- [x] T006 Create OTPCode model in resources/models.py (id, user_id FK, code_hash, purpose, generated_at, expires_at, used_at, attempts, max_attempts, invalidated)
- [x] T007 Create database migration script to add mfa_enrollments and otp_codes tables with foreign keys and indexes
- [x] T008 [P] Implement email service in resources/email_service.py (send_otp_email function using smtplib, environment variables for SMTP config)
- [x] T009 [P] Implement rate limiter in resources/rate_limiter.py (in-memory tracking, 3 requests per 15 minutes per user, cleanup old timestamps)
- [x] T010 [P] Add create_intermediate_token function in resources/auth.py (JWT with mfa_pending flag, 5-10 minute expiration, does not modify existing functions)
- [x] T011 [P] Add MFA request/response schemas in resources/schema.py (MFAEnableRequest, MFAEnableResponse, MFAVerifyRequest, MFAVerifyResponse, MFAResendRequest, MFAResendResponse)

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Enable Email OTP MFA (Priority: P1) 🎯 MVP

**Goal**: Users can enable email OTP MFA by requesting an OTP code and verifying it to complete setup

**Independent Test**: Can be fully tested by having a registered user enable MFA via email OTP. The test verifies that the user receives an OTP code, can enter it to complete setup, and MFA is successfully enabled on their account.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**  
> **SECURITY NOTE**: Security tests are MANDATORY per Constitution III (test coverage >90%, protection against common vulnerabilities)

- [x] T012 [P] [US1] Unit test for OTP code generation in tests/unit/test_mfa_service.py (6-digit numeric, cryptographically secure)
- [x] T013 [P] [US1] Unit test for OTP code hashing in tests/unit/test_mfa_service.py (Argon2 hashing, secure storage)
- [x] T014 [P] [US1] Integration test for /mfa/enable endpoint in tests/integration/test_mfa_endpoints.py (sends OTP, rate limiting, MFA already enabled)
- [x] T015 [P] [US1] Integration test for /mfa/verify-setup endpoint in tests/integration/test_mfa_endpoints.py (valid OTP, invalid OTP, expired OTP, exceeded attempts)
- [x] T016 [P] [US1] Security test for rate limiting in tests/security/test_rate_limiting.py (3 requests per 15 minutes, 429 response)
- [x] T017 [P] [US1] Security test for OTP validation in tests/security/test_otp_validation.py (brute force protection, 3 attempts limit)

### Implementation for User Story 1

- [x] T018 [US1] Implement generate_otp_code function in resources/mfa_service.py (6-digit numeric using secrets module, returns plain code)
- [x] T019 [US1] Implement hash_otp_code function in resources/mfa_service.py (Argon2 hashing, similar to password hashing)
- [x] T020 [US1] Implement create_otp_code function in resources/mfa_service.py (generate, hash, store in database with 5-minute expiration, invalidate old codes)
- [x] T021 [US1] Implement verify_otp_code function in resources/mfa_service.py (validate code, check expiration, track attempts, return success/failure)
- [x] T022 [US1] Implement enable_mfa_setup function in resources/mfa_service.py (check if already enabled, create OTP, send email, apply rate limiting)
- [x] T023 [US1] Implement complete_mfa_setup function in resources/mfa_service.py (verify OTP, update MFAEnrollment to enabled=True, enrolled_at=now, mark OTP as used)
- [x] T024 [US1] Implement /mfa/enable POST endpoint in main_handler.py (authenticated, calls enable_mfa_setup, returns 200/400/429)
- [x] T025 [US1] Implement /mfa/verify-setup POST endpoint in main_handler.py (authenticated, validates OTP code input, calls complete_mfa_setup, returns 200/400/401/403/429)
- [x] T026 [US1] Add security event logging for MFA setup requests in resources/mfa_service.py (log OTP generation, verification attempts, failures)
- [x] T027 [US1] Add error handling and validation in main_handler.py MFA endpoints (Pydantic validation, generic error messages per SEC-003)

**Checkpoint**: At this point, User Story 1 should be fully functional and testable independently. Users can enable MFA via email OTP.

---

## Phase 4: User Story 2 - Login with Email OTP MFA (Priority: P1)

**Goal**: Users with MFA enabled can log in using password authentication followed by OTP verification

**Independent Test**: Can be fully tested by having a user with MFA enabled attempt to log in. The test verifies that after successful password authentication, the user receives an intermediate token and an OTP code, can enter the OTP via the MFA verification endpoint to complete login, and receives the final access token.

### Tests for User Story 2 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**  
> **SECURITY NOTE**: Security tests are MANDATORY per Constitution III

- [x] T028 [P] [US2] Integration test for modified /login endpoint with MFA in tests/integration/test_login_flow.py (returns intermediate token when MFA enabled, final token when disabled)
- [x] T029 [P] [US2] Integration test for /mfa/verify-login endpoint in tests/integration/test_mfa_endpoints.py (valid OTP, invalid OTP, expired OTP, invalid intermediate token)
- [x] T030 [P] [US2] Security test for intermediate token validation in tests/security/test_otp_validation.py (token expiration, invalid token, replay attacks)
- [x] T031 [P] [US2] Security test for concurrent login attempts in tests/security/test_otp_validation.py (same OTP code, only one succeeds)

### Implementation for User Story 2

- [x] T032 [US2] Modify /login POST endpoint in main_handler.py (check MFAEnrollment.enabled, if enabled: generate OTP, send email, return intermediate token; if disabled: return final access token as before)
- [x] T033 [US2] Implement verify_login_otp function in resources/mfa_service.py (validate intermediate token, verify OTP code, mark OTP as used, return user email)
- [x] T034 [US2] Implement /mfa/verify-login POST endpoint in main_handler.py (accepts intermediate_token and otp_code, calls verify_login_otp, returns final access token, returns 200/400/401/403/429)
- [x] T035 [US2] Add security event logging for login MFA flow in resources/mfa_service.py (log OTP generation during login, verification attempts, failures)
- [x] T036 [US2] Add error handling for intermediate token validation in resources/mfa_service.py (expired token, invalid token, generic error messages)

**Checkpoint**: At this point, User Stories 1 AND 2 should both work independently. Users can enable MFA and log in with MFA.

---

## Phase 5: User Story 3 - Resend OTP Code (Priority: P2)

**Goal**: Users can request a new OTP code if they didn't receive it or it expired, invalidating the previous code

**Independent Test**: Can be fully tested by having a user request an OTP code, then request a new one. The test verifies that a new code is sent, the old code is invalidated, and the new code has a fresh 5-minute expiration.

### Tests for User Story 3 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**  
> **SECURITY NOTE**: Security tests are MANDATORY per Constitution III

- [x] T037 [P] [US3] Integration test for /mfa/resend-otp endpoint for setup in tests/integration/test_mfa_endpoints.py (new code sent, old code invalidated, rate limiting)
- [x] T038 [P] [US3] Integration test for /mfa/resend-otp endpoint for login in tests/integration/test_mfa_endpoints.py (new code sent, old code invalidated, intermediate token validation)
- [x] T039 [P] [US3] Security test for resend rate limiting in tests/security/test_rate_limiting.py (counts toward 3 requests per 15 minutes limit)

### Implementation for User Story 3

- [x] T040 [US3] Implement resend_otp_setup function in resources/mfa_service.py (authenticated user, invalidate old setup OTP, create new OTP, send email, apply rate limiting)
- [x] T041 [US3] Implement resend_otp_login function in resources/mfa_service.py (validate intermediate token, invalidate old login OTP, create new OTP, send email, apply rate limiting)
- [x] T042 [US3] Implement /mfa/resend-otp POST endpoint in main_handler.py (accepts purpose and optional intermediate_token, routes to appropriate function, returns 200/400/401/429)
- [x] T043 [US3] Add security event logging for OTP resend in resources/mfa_service.py (log resend requests, old code invalidation)

**Checkpoint**: At this point, User Stories 1, 2, AND 3 should all work independently. Users can enable MFA, log in with MFA, and resend OTP codes.

---

## Phase 6: User Story 4 - Administrative MFA Rollback (Priority: P3)

**Goal**: Administrators can disable MFA for users via code-based rollback mechanism for emergency situations

**Independent Test**: Can be fully tested by having an administrator use the code-based rollback mechanism to disable MFA for a user. The test verifies that MFA is disabled, the user can log in without MFA, and the administrative action is logged.

### Tests for User Story 4 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**  
> **SECURITY NOTE**: Security tests are MANDATORY per Constitution III

- [x] T044 [P] [US4] Unit test for disable_mfa_for_user function in tests/unit/test_admin_rollback.py (disables MFA, updates database, logs action)
- [x] T045 [P] [US4] Integration test for admin rollback in tests/integration/test_admin_rollback.py (user can login without MFA after rollback)
- [x] T046 [P] [US4] Security test for admin rollback logging in tests/security/test_admin_rollback.py (all actions logged, no API exposure)

### Implementation for User Story 4

- [x] T047 [US4] Implement disable_mfa_for_user function in resources/admin_rollback.py (updates MFAEnrollment.enabled=False, logs administrative action with timestamp and user_id)
- [x] T048 [US4] Add security event logging for administrative rollback in resources/admin_rollback.py (log all disable actions, admin identifier if available)
- [x] T049 [US4] Create admin rollback usage documentation (how to import and call function, Python shell example)

**Checkpoint**: All user stories should now be independently functional. Complete MFA system with administrative rollback capability.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] T050 [P] Add comprehensive error handling across all MFA endpoints (generic error messages, no sensitive data exposure)
- [ ] T051 [P] Add structured logging for all security events (MFA setup, OTP generation, verification, failures, administrative actions)
- [ ] T052 [P] Implement OTP code cleanup job/function (remove expired and used codes periodically)
- [ ] T053 [P] Add email template formatting improvements (better subject lines, body formatting, security notices)
- [ ] T054 [P] Add input validation improvements (Pydantic models for all endpoints, regex validation for OTP codes)
- [ ] T055 [P] Verify test coverage exceeds 90% for authentication flows (run pytest-cov, document coverage)
- [ ] T056 [P] Update API documentation (FastAPI auto-docs, ensure all endpoints documented)
- [ ] T057 [P] Run quickstart.md validation (test all scenarios from quickstart guide)
- [ ] T058 [P] Code review and refactoring (ensure no modifications to existing password auth code per FR-013)
- [ ] T059 [P] Performance testing (verify 1000 concurrent MFA verification requests per SC-005)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Foundational phase completion
  - User stories can then proceed in parallel (if staffed)
  - Or sequentially in priority order (P1 → P2 → P3)
- **Polish (Final Phase)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 2 (P1)**: Can start after Foundational (Phase 2) - Depends on US1 (needs MFA enrollment functionality)
- **User Story 3 (P2)**: Can start after Foundational (Phase 2) - Depends on US1 and US2 (needs both setup and login OTP flows)
- **User Story 4 (P3)**: Can start after Foundational (Phase 2) - Independent, can be done anytime

### Within Each User Story

- Tests (MANDATORY) MUST be written and FAIL before implementation
- Models before services (already in Foundational phase)
- Services before endpoints
- Core implementation before integration
- Story complete before moving to next priority

### Parallel Opportunities

- All Setup tasks marked [P] can run in parallel (T002, T003, T004)
- All Foundational tasks marked [P] can run in parallel (T008, T009, T010, T011)
- Once Foundational phase completes, User Stories 1 and 2 can start (US2 depends on US1 for MFA enrollment)
- All tests for a user story marked [P] can run in parallel
- User Story 4 can be done in parallel with other stories (independent)

---

## Parallel Example: User Story 1

```bash
# Launch all tests for User Story 1 together:
Task: T012 [P] [US1] Unit test for OTP code generation in tests/unit/test_mfa_service.py
Task: T013 [P] [US1] Unit test for OTP code hashing in tests/unit/test_mfa_service.py
Task: T014 [P] [US1] Integration test for /mfa/enable endpoint in tests/integration/test_mfa_endpoints.py
Task: T015 [P] [US1] Integration test for /mfa/verify-setup endpoint in tests/integration/test_mfa_endpoints.py
Task: T016 [P] [US1] Security test for rate limiting in tests/security/test_rate_limiting.py
Task: T017 [P] [US1] Security test for OTP validation in tests/security/test_otp_validation.py
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Test User Story 1 independently
5. Deploy/demo if ready

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → Test independently → Deploy/Demo (MVP - users can enable MFA!)
3. Add User Story 2 → Test independently → Deploy/Demo (users can log in with MFA)
4. Add User Story 3 → Test independently → Deploy/Demo (users can resend OTP)
5. Add User Story 4 → Test independently → Deploy/Demo (administrative rollback available)
6. Each story adds value without breaking previous stories

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: User Story 1 (Enable MFA)
   - Developer B: User Story 2 (Login with MFA) - starts after US1 complete
   - Developer C: User Story 4 (Admin Rollback) - can start immediately
3. After US1 and US2 complete:
   - Developer A: User Story 3 (Resend OTP)
   - Developer B: Polish phase tasks
4. Stories complete and integrate independently

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Verify tests fail before implementing (TDD per Constitution III)
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Avoid: vague tasks, same file conflicts, cross-story dependencies that break independence
- **CRITICAL**: Do not modify existing password authentication code (FR-013) - only add new functions and endpoints
