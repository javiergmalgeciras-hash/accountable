# Improve the harness

Run this at Deploy, after the review fixes and before the merge.

1. Look at what went wrong on this change: the review's findings, what the person corrected and what the checks caught.
2. For a mistake that has happened twice, add the correction to AGENTS.md or docs/REVIEW.md, or suggest a change to docs/STANDARDS.md for the person to make. If a tool can catch it, add it to the checks instead.
3. Remove anything out of date.
4. Improve this file, so that the next round makes a better change. Keep this as the last step.

## Lessons from the `.env` hook false positives

- Keep any benign-command exception exact and isolated. Test both the allowed literal output and denied reads or writes, including `.env.example` as a legitimate path, shell operators, and common glob, concatenation, and escape forms.
- Do not exempt shell searches because they contain an exclusion glob. Later patterns, explicit paths, and shell expansion can restore access. Describe the hook as a static tripwire, and keep the filesystem denial as the effective control.
- If safe searches that exclude `.env` become a recurring need, add a dedicated search command with strict argument validation and an unconditional `.env` exclusion. Test that it cannot accept re-inclusion patterns, explicit protected paths, or shell interpolation; do not broaden the general shell-hook exception.
- Run `npm run test:hooks` from `npm run check` so hook regressions fail the normal verification command.
