# Contributing

## Branch names

- `feature/<short-name>` for a new feature or task.
- `fix/<short-name>` for a bug fix.
- `docs/<short-name>` for docs-only changes.
- Never commit directly to `main`. Branch protection requires CI to pass and at least one review.

## Commit style

- Bootstrap: `bootstrap(phase-N): <what>`.
- After bootstrap: `feat(mN): <what>` or `fix(mN): <what>`.
- One idea per commit. Write the requirement ID in the commit body when it applies.

## Pull request rules

- One idea per pull request. Keep it small.
- Link the requirement ID and the spec (`specs/mN-*/spec.md`).
- Add or update tests with every change. A bug fix needs a new test.
- Run `make check` before you open the PR. It must pass.
- Update docs, the RTM, `CHANGELOG.md` and `STATUS.md` (see the table in `AGENTS.md`).
- A human reviews every PR before merge.

## Definition of done (for every task)

- [ ] Code matches the spec and the acceptance criteria.
- [ ] Tests added or updated. `make check` passes.
- [ ] Docs, RTM, `CHANGELOG.md` and `STATUS.md` updated.
- [ ] No hard rule broken. No secret committed.
- [ ] Pull request is small, linked to a requirement ID, and reviewed by a human.
- [ ] If the task touches login, auth tests and `docs/04-specs/auth.md` are updated.
- [ ] If the task touches the interface, English and Urdu are both checked, and no AI icon is added.
