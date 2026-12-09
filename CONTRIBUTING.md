# Contributing

## Workflow

- Work lands directly on `main` — that is the workflow this repo actually uses
  (see `git log`: small `feat(mN):` / `fix(mN):` / `docs:` commits straight to
  main). There is no branch-protection rule and no pull-request process.
- Branch names (`feature/<short-name>`, `fix/<short-name>`, `docs/<short-name>`)
  are still used for larger pieces of work that need a branch.
- CI (`.github/workflows/ci.yml`) runs on every push and must pass.
  Run `make check` before you push. It must pass.
- A human reviews non-trivial changes before they are pushed (teammate or
  supervisor review in chat, not a pull request).

## Commit style

- Bootstrap: `bootstrap(phase-N): <what>`.
- After bootstrap: `feat(mN): <what>` or `fix(mN): <what>`.
- One idea per commit. Write the requirement ID in the commit body when it applies.

## Before you push

- One idea per commit. Keep it small.
- Link the requirement ID and the spec (`specs/mN-*/spec.md`).
- Add or update tests with every change. A bug fix needs a new test.
- Run `make check` before you push. It must pass.
- Update docs, the RTM, `CHANGELOG.md` and `STATUS.md` (see the table in `AGENTS.md`).
- A human reviews non-trivial changes before they are pushed.

## Definition of done (for every task)

- [ ] Code matches the spec and the acceptance criteria.
- [ ] Tests added or updated. `make check` passes.
- [ ] Docs, RTM, `CHANGELOG.md` and `STATUS.md` updated.
- [ ] No hard rule broken. No secret committed.
- [ ] Commit is small, linked to a requirement ID, and reviewed by a human (for non-trivial changes).
- [ ] If the task touches login, auth tests and `docs/04-specs/auth.md` are updated.
- [ ] If the task touches the interface, English and Urdu are both checked, and no AI icon is added.
