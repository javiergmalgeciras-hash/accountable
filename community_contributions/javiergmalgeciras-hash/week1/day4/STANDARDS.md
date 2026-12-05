# Engineering Standards

These standards guide all code changes. Prefer correctness, clarity, and maintainability over cleverness. Apply them proportionately to the scope and risk of the change.

## 1. Readability and naming

- Use meaningful, consistent names that express intent and domain concepts.
- Write code that explains itself through its structure, naming, and types.
- Comment the why, not the what. Explain non-obvious decisions, constraints, and trade-offs. Keep comments accurate.
- Follow established language conventions and repository formatting rules.

## 2. Simplicity and design

- Choose the simplest design that satisfies the current requirements.
- Keep functions and modules focused, with clear responsibilities and explicit interfaces.
- Separate presentation, business logic, and data access where appropriate. Keep business rules independent of UI details.
- Avoid unnecessary abstractions, speculative features, and premature optimization. Extract abstractions when they clarify a genuine shared responsibility.
- Prefer composition and explicit dependencies over hidden coupling. Avoid duplicating business rules.

## 3. Correctness and reliability

- Make assumptions explicit. Handle edge cases, invalid inputs, and expected failures deliberately.
- Validate inputs at trust boundaries and enforce business invariants in the authoritative layer.
- Never silently swallow errors. Provide useful error messages and actionable diagnostics without exposing sensitive information.
- Protect data integrity with appropriate constraints, transactions, and concurrency controls. Consider retries and duplicate requests when relevant.

## 4. Security and privacy

- Never hardcode secrets or credentials, commit sensitive data, or expose them in logs.
- Enforce authentication and authorization on the trusted side. Apply least privilege and deny unauthorized access by default.
- Use safe, established APIs and parameterized queries. Avoid custom security mechanisms when proven alternatives exist.
- Minimize personal data collection and use only necessary dependencies.

## 5. Testing and verification

- Test observable behavior and business outcomes, not private methods or incidental implementation details.
- Cover critical paths, boundary conditions, failure cases, and regressions. Add or update tests when behavior changes.
- Keep tests deterministic, isolated, readable, and proportionate to risk. Control time, randomness, and external dependencies when necessary.
- Use unit, integration, and end-to-end tests where each provides meaningful confidence. Avoid excessive mocking and arbitrary coverage targets.
- Never weaken, skip, or delete valid tests merely to make a change pass.

## 6. Change discipline

- Understand the existing code, requirements, and conventions before making changes.
- Keep changes focused. Avoid unrelated refactoring, unnecessary dependencies, and breaking public contracts without explicit approval.
- Update relevant documentation, tests, and configuration alongside behavioral changes.
- Preserve existing functionality unless the requirements explicitly change it. Escalate material ambiguity, architectural conflicts, and destructive or security-sensitive decisions rather than guessing.

## 7. Definition of done

Before declaring a change complete:

- Confirm that it satisfies the requirements and acceptance criteria.
- Review the diff for correctness, clarity, security, and unintended changes.
- Run the relevant tests, linting, type checks, and build checks defined by the project.
- Report what was verified, what failed or could not be run, and any remaining risks. Never claim unverified checks passed.

Follow project-specific requirements and architectural decisions. If they conflict with these standards, surface the conflict rather than silently overriding either. Document material exceptions and their rationale.