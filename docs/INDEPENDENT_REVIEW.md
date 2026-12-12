# Independent Code Review (docs/INDEPENDENT_REVIEW.md)

## Scope and Context Limitations

**Truncated Diff:** The supplied independent-review.diff truncates inside backend/tests/test_postgres_integration.py (at line ~550) and omits the remainder of the diff (including frontend/, scripts/, docs/specs/, docs/STANDARDS.md, docs/STATUS.md, and docs/changes/<branch>/plan.md).

**Missing Auxiliary Specification & Plan Files:** docs/REVIEW.md requires reading docs/specs/*, docs/STANDARDS.md, and docs/changes/<branch name>/plan.md. Only docs/spec.md, docs/REVIEW.md, AGENTS.md, .agents/skills/brand/SKILL.md, and the partial Git diff were provided. Verification against detailed area specs, engineering standards, frontend components, and deployment scripts is limited to what is visible in the attached diff.

## Findings

### High

#### 1. Confirmed Defect: Orphaned Supabase Auth User on Account Creation Failure in PostgreSQL

**Category:** Data Integrity / Security / Correctness

**File Reference:** backend/app/services/accounts.py:187-273

**Evidence:**

```python
created_auth = create_auth_user(normalized_email, password)
account_id = str(uuid.uuid4())
try:
    if engine.dialect.name == "postgresql":
        with engine.begin() as connection:
            result = connection.execute(
                text(
                    "SELECT public.app_link_restored_student_account("
                    ":auth_user_id, :student_id, :email)"
                ),
...
except Exception:
    delete_auth_user(created_auth["auth_user_id"])
    raise
```

In delete_auth_user (backend/app/services/accounts.py:163-179), any httpx.HTTPError or non-2xx status code from Supabase's DELETE /auth/v1/admin/users/{auth_user_id} endpoint is silently swallowed (except httpx.HTTPError: return, and HTTP error status codes are not checked). Furthermore, in PostgreSQL, app_create_student_account (alembic/versions/0005_multi_user.py:134-136) raises 23503 (student unavailable) if the student is inactive or missing, or 23505 (UniqueViolation) if the email/student already has an account—which is not caught and translated into a clean DomainError (resulting in an unhandled HTTP 500 instead of 404/409).

**Potential Impact:** If database insertion fails (e.g., race condition, inactive student, duplicate student account) and the compensating delete_auth_user call fails transiently, an orphaned active user remains in Supabase Auth with valid credentials. Additionally, duplicate student account creation surfaces an unhandled 500 IntegrityError instead of a 409 conflict.

#### 2. Confirmed Defect: Cross-Process Concurrency Race on SQLite (MUTATION_LOCK Is In-Process Only)

**Category:** Data Integrity / Correctness

**File Reference:** backend/app/services/bookings.py:55, 362, backend/app/services/corrections.py:138, 272, backend/app/database.py:42-52

**Evidence:** In backend/app/services/bookings.py:

```python
with MUTATION_LOCK, engine.begin() as connection:
    if not lock_session_for_change(connection, session_id):
```

In backend/app/services/sessions.py:244-254, lock_session_for_change executes SELECT ... FOR UPDATE on PostgreSQL, whereas on SQLite it executes a plain SELECT sessions.id without starting an immediate write lock (BEGIN IMMEDIATE). MUTATION_LOCK is a process-local threading.RLock (backend/app/services/common.py:16).

**Potential Impact:** Under multi-worker or multi-process SQLite execution, two concurrent book_recovery or register_absence transactions can both pass the occupancy check before either writes, violating session capacity constraints (unlike exports.py:591, which explicitly issues BEGIN IMMEDIATE on SQLite).

#### 3. Confirmed Defect: StudentWrite Schema Accepts Ignored Account Fields (email, initialPassword)

**Category:** Business Rules / Security / Correctness

**File Reference:** backend/app/schemas.py:6-14, backend/app/routers/students.py:34-39

**Evidence:** StudentWrite defines email: str | None and initial_password: SecretStr | None, but POST /api/students (backend/app/routers/students.py:34-39) only passes name, phone, and groupIds to students.create_student(...), silently discarding email and initialPassword.

**Potential Impact:** API consumers sending email and initialPassword to POST /api/students receive a 201 Created response without any student account being created, violating the principle of least surprise and risking silent failure during onboarding workflows.

### Medium

#### 4. Confirmed Defect: Unhandled IntegrityError When Creating Duplicate Student Accounts or Revoking Absences with Active Recoveries

**Category:** Correctness

**File Reference:** backend/app/services/accounts.py:187-273, alembic/versions/0005_multi_user.py:134-146

**Evidence:** create_student_account wraps database writes in try ... except Exception: delete_auth_user(...); raise without catching sqlalchemy.exc.IntegrityError or DBAPIError (23503, 23505, 23514) to convert them into DomainError (404/409/422). Notice test_auth.py:495 explicitly asserts with pytest.raises(IntegrityError): accounts.create_student_account(...) at the service layer, which propagates as an unhandled 500 Internal Server Error through FastAPI's HTTP layer (backend/app/main.py only registers handlers for DomainError and RequestValidationError).

**Potential Impact:** Attempting to create a second account for a student who already has one (or for a nonexistent/inactive student ID via API) produces a 500 Internal Server Error instead of a structured 409/404 DomainError.

#### 5. Confirmed Defect: revoke_absence Does Not Lock recoveries Before Checking for Existing Bookings

**Category:** Data Integrity / Correctness

**File Reference:** backend/app/services/corrections.py:157-201

**Evidence:** In revoke_absence, PostgreSQL locks recovery_entitlements and sessions (FOR UPDATE), then checks:

```python
if connection.execute(
    select(recoveries.c.id).where(recoveries.c.absence_id == absence_id)
).first():
    raise DomainError(
        "Una ausencia con reserva de recuperación no se puede rectificar.", 409
    )
```

Although book_recovery also locks recovery_entitlements (FOR UPDATE), revoke_absence reads old (absences join recovery_entitlements) before acquiring FOR UPDATE (corrections.py:155-186), and only re-fetches old with for_update(of=(absences, recovery_entitlements)). If an absence had a recovery created in a legacy or edge state without locking the entitlement, or if entitlement_status was mutated concurrently before lock acquisition, the check relies solely on the entitlement lock. More importantly, move_recovery (corrections.py:303-336) executes the full join query three times (line 303, line 312, line 331), creating redundant round-trips and confusing lock ordering.

**Potential Impact:** Redundant database queries in move_recovery increase lock hold duration on recovery_entitlements and sessions, elevating contention under concurrent administrative and student booking operations.

#### 6. Confirmed Defect: deactivate_student Does Not Revoke or Handle Active Future Recovery Bookings

**Category:** Business Rules / Data Integrity

**File Reference:** backend/app/services/students.py:372-419

**Evidence:** When deactivating a student (deactivate_student_in_connection), the code sets students.active = False, deletes group_students memberships, and removes future session_students rows where the student does not have an accepted absence (students.py:381-409). However, it does not inspect or release future confirmed recoveries held by that student, nor does it expire/revoke available recovery_entitlements.

**Potential Impact:** A deactivated student continues to occupy a seat in future recovery sessions (occupancy_for_connection counts all recoveries with status == 'confirmed'), preventing active students from booking that spot. (Note: Unable to verify whether docs/specs/alumnos.md or docs/specs/ausencias-y-recuperaciones.md explicitly specifies preserving or releasing future recovery seats upon deactivation because those spec files were not included in the context.)

#### 7. Potential Risk: ban_auth_user and sign_out_token Fail Silently or Block Deactivation Rollback

**Category:** Security / Data Integrity

**File Reference:** backend/app/routers/students.py:64-73, backend/app/services/accounts.py:328-344

**Evidence:** In deactivate_student (backend/app/routers/students.py:70-73):

```python
auth_user_id = administration.deactivate_student_access(
    engine, student_id, actor, payload.reason
)
accounts.ban_auth_user(auth_user_id)
```

ban_auth_user (accounts.py:338-344) catches httpx.HTTPError and ignores non-2xx HTTP responses without raising or logging. While session_actor (backend/app/auth.py:28-29) checks actor.active in PostgreSQL on every API call (satisfying immediate API revocation), Supabase Auth's refresh token remains unbanned if the HTTP call to Supabase fails.

**Potential Impact:** If the Supabase Admin API is temporarily unreachable during student deactivation, the user's Supabase JWT can still be refreshed at Supabase Auth (though API endpoints on this backend will reject requests with 403 La cuenta está desactivada.).

#### 8. Potential Risk: restore_business_backup Does Not Allow Existing Administrator Account When Restoring

**Category:** Deployment Risks / Business Rules

**File Reference:** backend/app/services/exports.py:604-617

**Evidence:** _ensure_restore_destination_empty checks every table in BUSINESS_TABLES (which includes application_accounts at exports.py:36) and raises 409 El destino debe tener el esquema migrado y estar vacío if count > 0 (except for the default seeded recovery_policy row).

**Potential Impact:** If an operator runs the administrator bootstrap runbook (docs/runbooks/supabase-bootstrap-admin.md) before restoring a backup, restore_business_backup will refuse to run because application_accounts is non-empty. Conversely, restoring first leaves application_accounts with auth_user_id = NULL and active = False for all accounts (including administrators), requiring the bootstrap procedure to re-link the administrator account afterward. (Cannot verify exact runbook sequence because docs/runbooks/ is omitted from the diff.)

### Low

#### 9. Confirmed Defect: Typo/Encoding Corruption in Error Message (calendar.py)

**Category:** Correctness

**File Reference:** backend/app/services/calendar.py:64

**Evidence:** Line 64 (outside the modified hunk, visible in diff context) contains double-encoded UTF-8: "Indica una fecha y hora vÃ¡lidas para la sesiÃ³n.", whereas line 69 uses proper UTF-8 "Indica una fecha y hora válidas para la sesión.".

**Potential Impact:** Malformed Spanish characters returned to clients when startsAt is missing or not a string.

#### 10. Potential Risk: CI Workflow Removes Playwright E2E Execution

**Category:** Test Coverage / Deployment Risks

**File Reference:** .github/workflows/ci.yml:58-60

**Evidence:** .github/workflows/ci.yml changed run: npm run check to run: npm run check:quick (which, per AGENTS.md:26-27, skips Playwright end-to-end tests) and removed the playwright-report artifact upload step.

**Potential Impact:** Full-stack regressions across frontend authentication, routing, dark mode, and API integration are no longer gated in CI before merge.

#### 11. Confirmed Defect: get_session and list_sessions Do Not Filter Out Inactive Groups or Disabled Sessions Consistently

**Category:** Business Rules / Correctness

**File Reference:** backend/app/services/sessions.py:67-187, 247-284

**Evidence:** list_student_sessions (sessions.py:306) filters sessions.c.enabled.is_(True), and _eligible (bookings.py:236-237) filters both sessions.c.enabled.is_(True) and groups.c.active.is_(True). However, _detail (sessions.py:68-78) does not expose group.active in the returned dictionary, and list_sessions (sessions.py:247-284) returns sessions without checking group active status.

**Potential Impact:** Administrative calendar/session views may display sessions belonging to deactivated groups without indicating that the group is inactive.

## Summary of Positive Security & Integrity Controls Verified

- **PostgreSQL RLS & Role Isolation** (alembic/versions/0005_multi_user.py, 0007_verified_request_identity.py, 0008_alembic_version_rls.py): Properly enforces SET LOCAL ROLE authenticated, pilates.server_request = '1', and request.jwt.claims verification via app_verified_auth_user_id(), with SECURITY DEFINER helpers pinned to SET search_path = public, pg_temp and alembic_version protected by RLS.
- **Initial Password Gate** (backend/app/auth.py:34-37): require_actor blocks all require_administrator and require_student endpoints with HTTP 403 while must_change_password is True, allowing only /api/auth/* endpoints.
- **Student Privacy Isolation** (backend/app/services/portal.py:138-159): /api/portal aggregates reservedPlaces and freeSeats without exposing peer student names, phone numbers, or individual booking records.
- **Export & Spreadsheet Injection Safety** (backend/app/services/exports.py:124-141, 198-206): Excludes auth_user_id and credentials from JSON/XLSX exports, disables formula/URL parsing in XlsxWriter (strings_to_formulas: False, strings_to_urls: False), and uses REPEATABLE READ READ ONLY snapshots on PostgreSQL and explicit BEGIN transactions on SQLite.
- **Synthetic Auth Guardrails** (backend/app/synthetic_auth.py:8-60): Fails closed when PILATES_ENV, RENDER, or RENDER_SERVICE_ID indicates production or when DATABASE_URL is not SQLite.
