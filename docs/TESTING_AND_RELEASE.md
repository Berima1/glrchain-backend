# Testing, Verification and Release Procedure

## Testing principles

- Tests must exercise real application behaviour, not print success messages or call stubs that return fabricated results.
- External services may be mocked for deterministic unit/integration tests, but a mocked result must be labelled as such.
- Every critical security rule needs a negative test (attempt the forbidden action and verify it fails).
- Every release candidate must be tied to a Git commit SHA and a saved CI run.
- CI success is necessary but not sufficient for production readiness.

## Current CI workflow

The workflow is `.github/workflows/ci.yml`; the human process is documented in [CI and Review Workflow](CI_AND_REVIEW_WORKFLOW.md).

It is designed to run on pull requests to any base branch, pushes to `main`, merge-queue check requests and manual dispatch. This deliberately covers stacked PRs rather than filtering all PR checks to `main`.

The required jobs are:
1. API tests, clean PostgreSQL/PostGIS migrations, compilation, Ruff, dependency consistency and container build.
2. Trivy scan of the API image for HIGH and CRITICAL OS/library vulnerabilities.
3. pip-audit over API, development, worker and ML requirement sets.
4. Bandit static security analysis over `app` and `pipeline`.
5. Gitleaks scan over full Git history.
6. CodeQL security analysis.
7. Aggregate `required-quality-gates` check, which fails if any required job fails, is cancelled or is skipped.

Actions are pinned to full commit SHAs. Review and verify any SHA change before updating it. The aggregate gate is the stable status check intended for `main` branch protection.

**Important:** The workflow has been updated in the foundation PR. These are configured checks, not yet proof that the new jobs pass. Record the exact run URL, head SHA, outcome and scanner findings after the new workflow completes. Do not report success until all jobs and the aggregate gate are green on the exact current commit.

## API test coverage

The current foundation test suite is intended to cover:
- Liveness and database readiness.
- Account registration and login.
- Public users cannot elevate their role during registration.
- Protected endpoints reject requests without a bearer token.
- Reports persist and report descriptions are encrypted in the database.
- Report owners can read their own report; another user cannot.
- The fabricated intelligence endpoint is not exposed.
- Evidence upload fails closed if private storage is not configured.
- Evidence upload/download logic records and checks SHA-256 and enforces owner access, with storage calls mocked in CI.
- Production database configuration fails closed rather than silently falling back to SQLite.
- Firebase-mode ID-token verification, verified UID provisioning and rejection of password login.

Review the actual test file and current CI logs for the exact coverage at each commit. Passing tests do not replace a live GCP end-to-end test.

## Local developer commands

Use a supported Python version matching CI. In a clean virtual environment:

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m compileall -q app pipeline
ruff check app pipeline tests
alembic upgrade head
python -m pytest -q --strict-config
docker build --pull -t glrchain-backend:test .
```

The dependency vulnerability audit, Bandit, Gitleaks, CodeQL and Trivy checks are also run in CI. Database migration verification requires the test PostgreSQL/PostGIS service and the environment variables used by CI. Do not run destructive migration tests against a live production database.

## Pull-request workflow

Follow the **Define → Implement → Audit → Run CI → Fix → Re-verify → Confirm → Merge** sequence in [CI and Review Workflow](CI_AND_REVIEW_WORKFLOW.md).

Never:
- merge using an old green run for a different SHA;
- treat pending, skipped or cancelled jobs as successful;
- suppress a real scanner finding to obtain a green badge;
- make production deployments, billing upgrades or data cutovers part of an ordinary code merge.

## Required release evidence

A release candidate is not approved until the PR records:

- [ ] Commit SHA and CI run URL for that exact SHA
- [ ] All required jobs and aggregate gate green, with warnings explained
- [ ] Database migration reviewed and tested against a clean database
- [ ] Authorization-negative tests passed
- [ ] Encryption-key persistence, recovery and rotation documented
- [ ] Real private-bucket end-to-end test passed in staging
- [ ] Backup restore test passed
- [ ] Security review completed
- [ ] Dependency and container vulnerability scans reviewed
- [ ] Secret scan over repository history reviewed
- [ ] Observability, alerting and incident-response procedure tested
- [ ] Satellite detection validation evidence (before enabling detection)
- [ ] Blockchain deployment and independent transaction verification (before enabling anchoring)
- [ ] Project owner sign-off and rollback plan recorded

## Release states

- **Development:** rapid changes; synthetic data only.
- **Staging:** production-like configuration; controlled test data; end-to-end validation.
- **Production candidate:** all technical and operational release gates evidenced.
- **Production:** explicitly approved deployment with a named operational owner.

Do not call a scaffold, prototype or staging deployment "production-ready" solely because the web process starts or CI passes.
