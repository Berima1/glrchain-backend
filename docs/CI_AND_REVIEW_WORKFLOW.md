# GLRChain CI and Review Workflow

**Purpose:** enforce repeatable engineering checks and make defects visible before merge.  
**Scope:** source changes in this repository. This workflow does not approve production deployment or prove that untested cloud integrations work.

## CI triggers

`.github/workflows/ci.yml` runs on:
- Pull requests to any base branch (no base-branch filter, so stacked PRs are covered).
- Pushes to `main`.
- GitHub merge-queue check requests.
- Manual workflow dispatch.

Feature work remains pull-request-first. We do not need a separate push run for a branch that already has an open PR.

## Required automated gates

The workflow currently defines these jobs:

| Job | What it checks | Failure policy |
|---|---|---|
| API tests and PostgreSQL migrations | Install API/test dependencies, `pip check`, compile, Ruff, apply Alembic migrations to a clean PostgreSQL/PostGIS service, verify migration head, run the test suite, build the API container and scan it with Trivy | Blocking |
| Dependency vulnerability audit | Audit API, development, worker and ML requirement sets with pip-audit | Blocking |
| Python static security analysis | Bandit medium/high severity and confidence findings over `app` and `pipeline` | Blocking |
| Secret exposure scan | Gitleaks over full Git history, not only the latest diff | Blocking |
| CodeQL security analysis | CodeQL security-extended and security-and-quality queries for Python | Blocking |
| `required-quality-gates` | Aggregate gate that succeeds only when every job above succeeds | Stable branch-protection check |

Third-party GitHub Actions in this workflow are pinned to full commit SHAs rather than movable major-version tags. When updating an action, verify the intended release and its commit SHA, review its permissions and update this document/work log.

The workflow concurrency group is isolated by PR/ref and commit SHA. This prevents a slow cancelled dependency-resolution process from holding a newer head in the same pending group. Avoid repeated speculative commits while a full run is active; every new commit still requires its own final green check.

### What green CI means

Green CI means only that the configured automated checks passed for the exact commit SHA and workflow version. It does not prove:
- real Firebase Authentication integration or the correctness of all account recovery flows;
- real Firestore IAM, Security Rules, database indexes, backups or restore behaviour;
- real Cloud Storage upload/download, object retention or orphan cleanup;
- Ghana-specific satellite detection accuracy;
- immutable audit retention, blockchain anchoring, legal compliance or national operational readiness.

Any external integration must have a separately identified staging test and evidence record.

## Required local and PR verification protocol

Use this sequence for every material change:

1. **Define:** state the intended behaviour, threat boundary, affected routes/data, backward-compatibility risk and measurable acceptance criteria.
2. **Implement:** work on a feature branch. Add regression tests, negative security tests and documentation in the same PR. Keep secrets and real data out of fixtures.
3. **Audit:** review the complete diff and relevant call paths—not just the edited function. Check authentication, authorization, ownership, concurrency, cryptography, migration and failure/rollback paths.
4. **Run CI:** wait for the workflow associated with the exact PR head SHA. Open each job log and review advisories, annotations and warnings. A previous green SHA, cancelled job or pending job is not a pass.
5. **Fix:** correct the root cause; do not suppress a scanner, loosen a test or add an allowlist merely to make the badge green. Any accepted exception must be justified, narrowly scoped, time-limited and documented with an owner.
6. **Re-verify:** after each fix, rerun the full required workflow against the new head SHA. Confirm the aggregate `required-quality-gates` check is successful on that SHA.
7. **Confirm:** perform a final human review of the PR diff, CI SHA, migration/rollback impact, documentation and release boundary. For authentication, cryptography, migrations, evidence or privileged-role changes, obtain a second independent reviewer when one is available.
8. **Merge:** merge only after required checks are green, all review conversations are resolved, the owner approves the exact diff and no production action is implied by the merge. Deploy separately through an explicitly approved release procedure.

## Secret-scan exception register

The only current Gitleaks ignore entry is in the root `.gitleaksignore` file:

- Fingerprint: `9bdfdc7e628b8f494d4f2785c3ba98793ba63802:tests/test_api.py:generic-api-key:20`.
- Reason: this historical match was a fixed password fixture assigned inside a local FastAPI `TestClient` helper and used only to register/sign in a synthetic test account. It was not sent to Firebase or any external service.
- Remediation: the current test now generates a unique per-test password at runtime, so the fixed literal will not be reintroduced.
- Scope: one exact historical finding only. The ignore does not disable the generic API key rule, the file, or the test directory. Any different fingerprint remains blocking.

Do not add a broad test-path or generic-rule allowlist. If a future finding may be a real credential, verify its ownership and revoke/rotate it before considering any ignore entry.

## Recommended protection for `main`

The repository's GitHub Rulesets listing was empty when checked on 2026-12-29. A subsequent live GitHub branch lookup on 2026-12-31 reported `protected: false`, protection disabled, required-status enforcement off, and no required check contexts. Branch protection for `main` is therefore **not enabled in the current GitHub branch metadata**. The repository owner must configure and verify a ruleset or classic branch protection before merge consideration.

The repository owner should inspect **Settings → Rules → Rulesets** (or **Settings → Branches** for classic protection) and apply a ruleset targeting `main`:

- Require a pull request before merging; no direct pushes to `main`.
- Require the status check named exactly `required-quality-gates`.
- Require all PR conversations to be resolved.
- Block force pushes and branch deletion.
- Apply the rules to administrators as well, unless an explicitly documented emergency bypass is required.
- Prefer one approval from a different reviewer for high-impact changes when an independent reviewer is available. The PR author cannot approve their own PR.
- Do not select old or unstable individual job names as required checks when the aggregate gate is available.

After saving the ruleset, test it with a harmless draft PR and confirm that a failing required check prevents merging. Do not enable a merge queue until its required check integration has been verified.

## Human review checklist

Before merge, confirm:
- [ ] The PR scope is cohesive and the diff contains no unrelated changes.
- [ ] All changed routes have authentication and authorization tests.
- [ ] User role and ownership values are loaded from trusted server-side state.
- [ ] Database migrations are tested on a clean disposable database and their rollback/data-loss risks are recorded.
- [ ] Evidence operations fail closed and validate the exact stored object and digest.
- [ ] Audit events do not contain tokens, passwords, plaintext report text or unnecessary personal data.
- [ ] Every failed CI finding was investigated; no scanner was disabled to bypass a failure.
- [ ] The latest CI run is for the current head SHA, with all jobs and the aggregate gate successful.
- [ ] No deployment, billing upgrade or production data cutover is hidden in the merge.
- [ ] The project owner approves the exact final diff.

