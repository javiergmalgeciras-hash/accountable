# Review policy

Every change is reviewed against this policy before it merges. The reviewer reports its findings and doesn't change any code.

Read `docs/spec.md` first, then only the files under `docs/specs/` for the product areas affected by the change. When the change restructures the specification itself, review every area file.

## Passes

Make a separate pass over every change for each of these:

- **Bugs:** the code does what it's meant to, including when something goes wrong.
- **Security:** no secrets or personal data are exposed, and nobody can do what they shouldn't.
- **Matches the current change:** the change does what `docs/spec.md`, the relevant `docs/specs/` area files, and `docs/changes/<branch name>/plan.md` say, with nothing missing and nothing extra.
- **Engineering standards:** check the change against `docs/STANDARDS.md` and report applicable violations or documented exceptions.
- **Unspecified behavior:** flag code that implements behavior not described by `docs/spec.md` or the relevant area files.

## Important

An Important finding must be fixed before the change merges. A finding is Important if the change breaks behavior that should work, leaks data or breaks a rule in AGENTS.md.

## Nits

A nit is a small point, such as style or naming, that doesn't block the merge. Report at most five per review.
