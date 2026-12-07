# Intent: multi-user Pilates studio and student portal

## Problem

The Pilates application currently focuses on managing students, classes, absences and recovery bookings locally. Students cannot sign in to manage their own classes or recoveries, and the administrator handles most operations.

The studio also needs more flexible scheduling, configurable recovery policies and faster ways to register absences.

## Proposed outcome

A Pilates studio shares one web application with two roles: Administrator and Student.

The administrator manages students, accounts, groups, schedules, absences, recoveries and studio settings.

Students sign in to view their own classes and recovery bookings, report absences and book eligible recoveries. They can see each class's total capacity, reserved places and available places, but never other students' names, phone numbers or individual bookings.

The administrator can create one-off classes, set an end date for recurring groups, distinguish holidays visually and register absences quickly by searching for a student.

Recovery compatibility depends only on class type: individual classes recover into individual classes, and group classes recover into group classes. Level and modality do not restrict recoveries.

The administrator can configure the minimum absence notice in hours and the recovery period in calendar days, with defaults of 24 hours and 7 days. Changes never apply retroactively.

A global administrator search finds students and groups. A menu under the signed-in user's initials provides light, dark and system themes, and sign-out.

The application remains responsive, with particular attention to Android mobile devices.

## Constraints

- Production data lives in PostgreSQL on Supabase, still through SQLAlchemy Core. Automated tests retain isolated SQLite databases.
- Authentication uses Supabase Auth with email and password.
- There are exactly two roles: Administrator and Student.
- Only administrators can create student accounts. There is no public sign-up page.
- The first Administrator account is bootstrapped manually and securely through Supabase. Roles, account status and the mandatory-password-change flag are assigned and enforced by the backend, never trusted from request fields or editable Auth metadata.
- Full name and phone number are mandatory for every student. Student names may be duplicated. Phone numbers are normalized before uniqueness validation and must be unique.
- Phone numbers are stored in E.164 format; numbers without an explicit country use Spain as the default. The studio business timezone is `Europe/Madrid`.
- Each authenticated student has a unique email address. Their account is linked to the student record through an immutable internal student identifier that is independent of name, phone number and email.
- When creating a student account, the administrator provides the student's email address and establishes an initial password, then communicates the initial credentials privately to the student. Students must change the initial password on first sign-in.
- While the initial password change is pending, the backend denies every business API route, including direct requests that bypass frontend navigation; only the initial password-change and sign-out operations remain available.
- Deactivating a student disables that student's application access while preserving the student record and historical business records.
- Passwords are never stored in application business tables or exposed through logs or API responses. Automated password recovery is outside the scope of this change.
- The browser holds only the Supabase publishable key. The backend validates authentication and enforces authorization on protected API requests.
- A server-only privileged credential is used solely for Supabase Auth administration and is separate from ordinary business database access.
- Students cannot retrieve other students' personal information through the API, even when bypassing the frontend.
- Relevant business records track who created them and who last modified them.
- Studio recovery policy is global and administrator-configurable. The minimum notice is a non-negative whole number of hours; the recovery period is a positive whole number of calendar days.
- Each eligible absence generates exactly one recovery entitlement. An absence that does not satisfy the applicable minimum notice requirement generates no entitlement.
- Unused entitlements expire at the end of their applicable recovery period. Expired entitlements cannot be accumulated, transferred or reused.
- A missed confirmed recovery booking consumes its entitlement and generates no additional entitlement.
- Existing entitlements retain the policy conditions applicable when the absence was registered, including after a policy change.
- Preserve advance recovery booking. A recovery session may take place on the same local calendar date as the original class only if it starts after the original session ends. The target date must remain within the entitlement period, whose final local day is inclusive. Students cannot cancel confirmed recovery bookings.
- Individual classes have capacity 1; group classes have capacity greater than 1. This is the only class-type compatibility criterion for recovery.
- Recovery bookings respect available places. Concurrent requests must not overbook classes or consume the same recovery right twice.
- A one-off group has one selected class date and is visually distinguishable in the calendar.
- A recurring group may have an end date, after which no future classes are generated. Historical records remain available.
- Recurring groups continue to generate scheduled classes on holidays. Holidays are informational and visually distinguishable; they do not automatically cancel classes or prevent bookings.
- Administrators can correct student and group information without changing stable identifiers or rewriting historical records. Each successful correction records actor, timestamp, reason and before/after values.
- An administrator may revoke an erroneous accepted absence only while its entitlement is unused (available or expired) and has no recovery booking. The operation changes the absence from accepted to revoked, changes its unused entitlement to revoked, and restores the original class place in one transaction. If restoring the place would exceed capacity, the whole correction is rejected. Historical rows are retained.
- Correcting an erroneous absence never transfers or silently creates a recovery entitlement. If the administrator includes a replacement absence in the same correction, it goes through the normal eligibility rules and creates at most one entitlement only when eligible; if that replacement is ineligible, the combined correction is rejected atomically. A valid revoke-only correction remains available.
- An administrator may correct an erroneous confirmed recovery booking by moving it to another eligible future session of the same class type, within the original entitlement period and with available capacity. The booking stays confirmed and its entitlement stays consumed; the old place is released and the new place reserved atomically. Completed bookings and consumed entitlement state cannot be modified. Students cannot cancel confirmed bookings.
- The administrator's quick absence action lets them search for a student, choose one of their classes and record the absence.
- Administrator search ignores case and finds students by name or phone, and groups by name, level or modality where applicable. Search behaves consistently on SQLite and PostgreSQL.
- The user menu remembers the chosen theme. System follows the device's setting.
- Administrators have a responsive area named “Copias de seguridad y exportación” with two on-demand downloads: an Excel workbook (`.xlsx`) with separate worksheets for each business entity, and a versioned JSON business backup. The controls show loading, success and error states. Both backend endpoints authorize the Administrator and include relevant business records, settings, audit history and stable identifiers/relationships required for restoration; neither includes passwords, authentication tokens or infrastructure secrets. Filenames include the generation date/time, and each file represents one consistent data snapshot. Spreadsheet text is written safely so user-controlled values cannot become formulas.
- The Administrator downloads a JSON backup weekly and retains the latest four copies in a protected local or cloud location. The Administrator is responsible for protecting and disposing of downloaded files containing personal data. No automated backup scheduling or external storage integration is added.
- The JSON restores business data only. Supabase project infrastructure and Auth credentials are separate; restored student records are securely linked to newly created Auth accounts by stable internal account/student identifiers and verified login email. No custom restoration UI is required.
- Existing or included Supabase plan capabilities may be used for infrastructure recovery, but this change adds no paid backup service, PITR or Enterprise upgrade and does not claim that a business-data export restores Supabase infrastructure or Auth.
- The settings live in `.env`, including DATABASE_URL, MIGRATION_DATABASE_URL, SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY; the privileged Supabase Auth credential is server-only. Secrets are never committed.
- End-to-end tests and ui-check use synthetic accounts and isolated data, never real passwords or the live Supabase project. CI needs no secrets.
- Approval of privacy and retention measures is mandatory before real student data is used; it does not block synthetic development, automated tests or CI.
- The application requires an internet connection to use Supabase. Automated tests continue working offline.
- The app deploys to Render as one web service: FastAPI serves the built frontend and API. A render.yaml describes deployment, and Supabase settings are entered in Render rather than stored in the file.
- PostgreSQL migrations use a separate migration role and `MIGRATION_DATABASE_URL` during controlled application startup. A PostgreSQL advisory lock prevents concurrent startup migrations; startup/readiness fails if migrations fail. Ordinary business queries and privileged Supabase Auth administration use separate credentials and clients.
- Preserve existing engineering standards, security hooks, subagents and brand identity.
- Keep unit tests fast and avoid new dependencies unless the subsequent plan justifies them.
- Preserve existing Pilates functionality and business rules unless explicitly superseded here.

## Not in this change

- Additional user roles.
- Public student registration.
- Payments or subscription billing.
- WhatsApp integration and automated notifications.
- Multi-studio or multi-tenant management.
- Migrating existing local SQLite data into Supabase. The cloud database starts with synthetic sample data.
- Detecting incompatible persistent local SQLite rows is allowed, but the preflight must preserve rows/history and report issues without inventing personal information or silently repairing/deleting records.
- Automated backup scheduling, external storage integrations, paid backup infrastructure, PITR/Enterprise upgrades, and a custom restoration UI.
- Full Supabase infrastructure or Auth recovery from the business JSON file.
- Google sign-in and magic links.
- Automated password recovery.
- Changes to existing business rules not explicitly agreed in this intent.

## Success criteria

1. `npm run check` passes without connecting to Supabase, with or without Supabase settings in `.env`.
2. Unauthenticated users cannot access protected application pages or API routes.
3. Administrators can manage the studio; students can access only their authorized functionality.
4. Students can view their own classes and bookings, report absences and reserve eligible recoveries without accessing other students' personal information.
5. The calendar displays accurate class capacity and reservation counts.
6. Individual/group recovery compatibility works without restrictions based on level or modality.
7. The administrator can change the absence notice and recovery period; each eligible absence grants exactly one entitlement, ineligible absences grant none, and existing entitlements retain their original conditions.
8. One-off classes and recurring group end dates work as described. Recurring classes continue on holidays, which are visually distinguished and do not prevent bookings.
9. The quick absence action allows searching for a student and selecting the affected class.
10. Administrator search finds students and groups using partial, case-insensitive queries.
11. The user menu remembers light, dark or system theme preferences and supports signing out.
12. Administrators can correct student/group data, revoke an erroneous absence with an unused entitlement subject to capacity, and move an erroneous confirmed future recovery booking to an eligible session. Corrections are atomic, audited with actor/time/reason/before/after, preserve history and never modify a consumed entitlement or create/restore a right outside normal eligibility.
13. Administrators can download dated Excel and versioned JSON exports on demand from the protected export area. Both include complete business data, settings and audit history in a consistent snapshot, preserve identifiers/relationships, prevent spreadsheet formula injection, and exclude credentials, tokens and infrastructure secrets. The Administrator can retain four weekly JSON copies and restore business data using the documented tested procedure.
14. The interface works on desktop and mobile, and preserves existing brand standards.
15. The built application runs locally in its Render-style deployment configuration, with real Supabase authentication only during explicit manual validation.
16. Existing Pilates business rules and functionality continue to work unless explicitly superseded.
17. Student names may be duplicated; full names and phone numbers are mandatory; phone numbers are normalized before uniqueness validation; authenticated student emails are unique; and student records use immutable internal identifiers independent of those values.
18. Administrators create student accounts with an initial password communicated privately; students must change it on first sign-in, and passwords never enter business tables, logs or API responses.
19. Unused recovery entitlements expire at the end of their applicable recovery period and cannot be accumulated, transferred or reused. A recovery on the original class's local date is allowed only after the original session ends; all target dates remain within the inclusive entitlement period. A missed confirmed recovery booking consumes its entitlement without granting another.
20. Deactivating a student disables their application access while preserving their student record and historical business records.
