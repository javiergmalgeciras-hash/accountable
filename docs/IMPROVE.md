# Improve the harness

Run this at Deploy, after the review fixes and before the merge.

1. Look at what went wrong on this change: the review's findings, what the person corrected and what the checks caught.
2. For a mistake that has happened twice, add the correction to AGENTS.md or docs/REVIEW.md, or suggest a change to docs/STANDARDS.md for the person to make. If a tool can catch it, add it to the checks instead.
3. Remove anything out of date.
4. Keep the harness lean. Place each lesson in the most appropriate document or automated check. Avoid duplicating instructions across files. Prefer automated enforcement over written reminders whenever practical. Do not turn isolated, project-specific incidents into permanent general rules without sufficient justification.
5. Improve this file, so that the next round makes a better change. Keep this as the last step.

## Lessons from the `.env` hook false positives

- Keep any benign-command exception exact and isolated. Test both the allowed literal output and denied reads or writes, including `.env.example` as a legitimate path, shell operators, and common glob, concatenation, and escape forms.
- Do not exempt shell searches because they contain an exclusion glob. Later patterns, explicit paths, and shell expansion can restore access. Describe the hook as a static tripwire, and keep the filesystem denial as the effective control.
- If safe searches that exclude `.env` become a recurring need, add a dedicated search command with strict argument validation and an unconditional `.env` exclusion. Test that it cannot accept re-inclusion patterns, explicit protected paths, or shell interpolation; do not broaden the general shell-hook exception.
- Run `npm run test:hooks` from `npm run check` so hook regressions fail the normal verification command.

## Lessons from the dark-mode review

- Check rendered contrast in interactive states. A palette can pass at rest and fail on hover; exercise computed foreground/background colors and the keyboard focus indicator instead of relying only on token values or screenshots.
- When Vite/esbuild startup or process cleanup is unreliable on Windows, run E2E against the production build with Vite Preview and let the runner own the API and preview process lifecycle. Confirm the child processes close after the run.

## Lessons from the multi-user Deploy review

- Review operator scripts using the connection they really open; restore must use the migration URL and avoid application role switching.
- Document and exercise local login without Supabase through seeded synthetic accounts; startup must reject synthetic auth outside SQLite development, including production.
- When historical data migration is outside approved scope, make the SQLite preflight stop before DDL and verify the prior schema version and rows remain intact.
- Check for any existing absence for the same student and class before current notice eligibility; include revoked and rejected rows. Cover the admin repeat and the student portal after the class starts, asserting HTTP 409 and unchanged absence/entitlement history. For notice-window tests, choose a student/session with no prior absence record.
- Treat `seed` and `empty` as related-data workflows: remove audit rows and linked accounts before deleting students, and cover reseeding. Guard the CLI before migrations and the operation functions before confirmation or writes; test PostgreSQL targets and production markers.
- Treat ordinary profile/group edits and student deactivation as auditable changes: require a backend-derived actor and reason, capture before/after values in the same transaction, and cover the ordinary, correction, and deactivation routes.
- Auth and business data do not share a transaction: verify compensating Auth deletion responses and surface cleanup failures; translate database integrity errors into API domain errors and test the PostgreSQL SQLSTATEs in the isolated harness. After restore, test that operator bootstrap re-links an existing Administrator row without changing its stable business ID or password-change gate.
- Keep test artifact writes aligned with helper return types: `exports.export_json()` returns UTF-8 `bytes`, so tests persisting its payload must use `write_bytes()` and leave the production export contract unchanged.
