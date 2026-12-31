# GLRChain Engineering Work Log

## 2026-10-25 — Foundation hardening and documentation

### Starting point reviewed

Inspected the live GitHub contents of `Berima1/glrchain-backend` and found broken/missing database session wiring, a report insert into a table not represented in the ORM model, local file evidence storage, public endpoints without sufficient authentication, hard-coded intelligence alerts, a fake `0xDEMO` anchor, unimplemented NBR/SAR/U-Net modules, and placeholder CI tests.

### Repository workflow

- Created feature branch: `foundation/production-hardening-2026-10`.
- Opened draft PR: [#1 — GLRChain foundation hardening](https://github.com/Berima1/glrchain-backend/pull/1).
- Kept `main` untouched and did not intentionally deploy the branch.
- Replaced the placeholder CI workflow with compilation, PostgreSQL/PostGIS migrations, API tests and Docker image build.
- A prior foundation commit `eb4862dad3e0969fc1eeb93231adeb8e027d283b` passed the then-current workflow: 8 tests passed, migration passed, and Docker build passed. Later changes to audit-chain handling, Firebase authentication, and migrations were subsequently added; the latest verification must be checked against the newest commit before merging.

### Implementation changes in the branch

- Centralised async database engine/session and URL normalisation.
- Added report/evidence models and Alembic migration steps for roles, ownership, timestamps, evidence metadata, audit events and Firebase UID mapping.
- Added local-mode short-lived bearer JWT authentication with server-controlled roles and password-hash upgrade logic.
- Added Firebase ID-token verification/provisioning path for production; production startup requires Firebase provider configuration.
- Added description encryption and later location encryption with explicit key versions; legacy encrypted descriptions are marked version 1 and legacy plaintext locations version 0 rather than silently rewritten.
- Added private GCS evidence code with file signature/size limits and SHA-256 validation.
- Added transactional hash-chained audit events for registration/login/report/evidence/admin-stat operations, plus privileged verification and event listing.
- Added a controlled one-time initial-admin command (not an HTTP route).
- Removed inactive fake intelligence/scoring/anchoring and temp-file evidence route modules from the branch.
- Added API-only, optional worker, and optional ML dependency lists.
- Added architecture, project charter, data dictionary, threat model, Google Cloud setup, operations runbook, testing strategy, release gates and architecture decisions.

### Known limitations and actions

- Real Google Cloud resources are **not** provisioned/validated by this change.
- Current Firebase token verification path requires a real Firebase project/service identity integration test.
- Current GCS upload/retrieval path requires a real private staging bucket test.
- Audit chain is tamper-evident but not immutable; independent audit export/retention is not yet implemented.
- Legacy report data may need a verified key/ownership migration before moving from Render.
- No validated satellite change-detection pipeline is implemented.
- No real blockchain contract deployment/transaction anchoring is implemented.
- Further tests are required for final commit, including audit chain concurrency/tamper test, Firebase mode, fresh/upgrade migrations, and Docker build.
- Review the complete PR diff; do not merge while checks are pending/failing and do not deploy until all release gates that apply are approved.


### Additional hardening after the initial audit/Firebase pass

- New report locations are encrypted alongside descriptions. Migration `0005_location_encryption` marks old plaintext locations as version 0 and widens the database field to safely hold ciphertext. The downgrade is intentionally blocked because shrinking back to the old width could truncate encrypted values.
- Added a strict CORS origin allowlist; production startup and the Cloud Run release workflow require approved frontend origins.
- Changed initial administrator bootstrap to require a pre-approved, verified Firebase UID and to create a Firebase-backed admin profile, not a local-password account that production Firebase mode would reject.
- Current CI must be rechecked at the newest commit to verify these later code and test changes; earlier green results do not automatically apply to newer commits.


### Sentinel-2 surface-change screening stage

- Added `pipeline/eo_change.py`, a real offline processor for two co-registered Sentinel-2 L2A analysis-ready stacks. It validates band order, provenance, product dates, CRS/grid, pixel size, quantification value and per-band BOA offsets; masks invalid SCL classes and water; calculates NDVI, BSI and NBR changes; requires multiple explicit threshold signals; labels connected regions; filters by area; and writes a GeoTIFF candidate mask, WGS84 GeoJSON and a SHA-256 run manifest.
- Added deterministic synthetic-raster tests for radiometric offset handling, clouds, candidate polygon output, area filtering, CRS conversion, no-change scenes, grid mismatch, acquisition ordering, and invalid thresholds.
- Added the satellite pipeline method/metadata/outputs/limitations document and updated architecture/README/testing docs.
- Important limitation: the stack preparation tool, official Copernicus catalog/search/download, durable Cloud Run worker, database candidate ingestion, Ghana-specific threshold calibration, accuracy report, and human review workflow remain outstanding. These outputs are surface-change candidates only, not determinations of galamsey or illegality. Tests use synthetic pixels and do not establish real-world detection accuracy.


## Documentation baseline — 2026-10-25

Added/updated the following review documents on the foundation branch:

- `PROJECT_STATUS_AND_LIMITATIONS.md`
- `GOOGLE_CLOUD_DEPLOYMENT.md`
- `SATELLITE_DETECTION_DESIGN.md`
- `TESTING_AND_RELEASE.md`
- `DECISION_LOG.md`

These documents intentionally distinguish code that exists from behaviour verified by automated tests, resources that require external provisioning, and capabilities that are not yet operational. The GCP guide is a runbook, not evidence that cloud resources have already been provisioned. The satellite document is a target design, not a deployed detection algorithm.

## Documentation completeness update — 2026-10-25

The documentation set was expanded to include the central index, explicit release gates, threat model, evidence chain-of-custody requirements, data dictionary, and operations runbook. The PR description links to the review documents. The complete set is indexed in [docs/README.md](README.md).

These are design and governance artefacts, not evidence that GCP resources, the satellite processing pipeline, or blockchain anchoring are deployed. The latest CI run must be checked against the final head SHA before any merge; a queued/pending run is not a pass.


## 2026-12-29 — CI hardening and audit-to-merge workflow

### Workflow changes on the foundation review branch

- Removed the pull-request base-branch restriction so stacked pull requests are included in CI.
- Added explicit PostgreSQL/PostGIS migration-head verification, `pip check`, strict pytest configuration and a container build with high/critical Trivy scanning.
- Added pip-audit matrix coverage for API, development, worker and ML requirement sets.
- Added Bandit medium/high-severity static security checks over `app` and `pipeline`.
- Added Gitleaks over full Git history.
- Added CodeQL security-extended and security-and-quality analysis for Python.
- Pinned third-party GitHub Actions to full commit SHAs after resolving their current release tags.
- Added aggregate `required-quality-gates` check. It fails if any required validation/security job fails, is cancelled or is skipped.
- Avoided duplicate feature-branch push and PR runs; pull requests are the feature-branch validation path, while `main` remains checked on push.

### Governance and review process

- Added `docs/CI_AND_REVIEW_WORKFLOW.md` with the defined sequence: Define → Implement → Audit → Run CI → Fix → Re-verify → Confirm → Merge.
- Updated testing/release guidance, release gates, security policy and docs index.
- Repository Rulesets API returned an empty list on 2026-12-29. The connected integration could not read classic branch-protection settings (403), so classic protection status remains unverified. The owner must inspect Settings → Rules / Branches and configure `main` to require `required-quality-gates`, PR review and conversation resolution, and block force pushes/deletion.

### Validation status

- The new CI workflow has been committed on `foundation/production-hardening-2026-10` and is expected to run on the exact latest PR head.
- The new scanners and container scan have not yet been evaluated against the new workflow. Their results must be inspected individually, findings fixed rather than suppressed, and the full workflow rerun against the final head SHA.
- The Firestore architecture PR is stacked on this foundation branch; it must receive CI from the new no-base-filter PR workflow after its head is updated and checks are confirmed.
- No merge to `main`, deployment, billing upgrade, Firestore data write, or migration cutover was performed.


## 2026-12-31 — Trivy pip-embedded SBOM finding

### Finding and evidence

- Rechecked PR #1 head `1fb20d42047251e49c8cba9953782446e0433274` and workflow run [52516633015](https://github.com/Berima1/glrchain-backend/actions/runs/52516633015).
- API tests, Ruff, PostgreSQL/PostGIS migrations, migration-head verification, Docker build, and the patched installed-setuptools/ensurepip assertions passed. The Trivy HIGH/CRITICAL gate failed, so `required-quality-gates` correctly failed.
- Trivy 0.69.3 reported `setuptools 70.3.0` / `CVE-2025-47273` while the image assertion confirmed the installed distribution was at least `78.1.1` (the prior scan log showed `84.2.1`). The scanner log emitted its warning that a third-party SBOM may lead to inaccurate vulnerability detection. The JSON-derived diagnostic did not include a source `PkgPath`; its fallback printed the package identifier.
- This matches the documented Trivy behaviour where pip's embedded `pip/_vendor/bom.cdx.json` (a BOM for pip's own build-time/vendored components) is interpreted as an inventory of packages installed in the target image. The file is not the installed distribution metadata for setuptools.

### Narrow correction

- Added a CI provenance step that reports the setuptools component(s) and exact path from pip's embedded BOM when that file exists.
- Configured the pinned Trivy Action's supported `skip-files` input for exactly `**/pip/_vendor/bom.cdx.json`. This excludes that embedded inventory file from Trivy file discovery; it does not ignore setuptools, the CVE, Python package scanning, OS package scanning, or any other image file.
- No Trivy scanner was disabled, no severity threshold was lowered, and no package-wide or CVE-wide ignore rule was added. The installed setuptools version and obsolete ensurepip wheel assertions remain in place.

### Verification pending

- The complete workflow must run against the new exact PR #1 head SHA. The provenance step must confirm whether the embedded BOM contains the stale setuptools component, the Trivy report must be inspected for remaining HIGH/CRITICAL findings, and `required-quality-gates` must succeed before this issue can be closed.
- Existing unresolved CodeQL review threads in `app/routes/reports.py` remain separate review findings and still require inspection/resolution.
- No merge, deployment, billing change, or production data operation was performed.


## 2026-12-31 — Trivy verification follow-up and CodeQL log-injection fixes

### Exact CI result at the preceding head

- Workflow run [52962089181](https://github.com/Berima1/glrchain-backend/actions/runs/52962089181) completed successfully on `baea543014868af304aca94b9fae47d32e428185`; all eight validation jobs and `required-quality-gates` passed.
- Its Trivy report contained zero HIGH/CRITICAL findings after the narrowly scoped `skip-files` input was applied. The prior setuptools finding no longer appeared, while the installed distribution assertion still reported setuptools `84.2.1`.
- The run log review caught that the new pip-BOM provenance diagnostic invoked Docker without `-i`; its script was echoed in the log but stdin was not actually passed to Python. This was a verification defect in the diagnostic, not a scanner bypass. The next commit corrects it with `docker run -i`; the provenance output must be inspected in the next run before confirming the exact embedded component inventory.

### CodeQL log-injection findings

- Reviewed the two unresolved CodeQL review threads in `app/routes/reports.py` for the evidence download route.
- Both findings traced to the route's caller-supplied `evidence_id` being interpolated into the storage-failure and evidence-integrity log messages.
- Replaced those messages with fixed text that does not include the request parameter or another user-controlled value.
- Extended the existing private-evidence API test to exercise storage failure and SHA-256 mismatch paths, asserting the log messages are constant and do not contain the evidence identifier.

### Current status

- The changes above are committed for verification on the new PR #1 head. The full CI workflow, including CodeQL and the aggregate `required-quality-gates`, must pass again on that exact new SHA.
- Current GitHub branch metadata reports `main` as unprotected, with required status-check enforcement off and no required contexts configured. The repository owner must configure and verify branch protection before merge consideration.
- PR #2 remains stacked against the foundation branch and must be reconciled to the final reviewed foundation head before it can be validated. No merge, deployment, billing change, or production data operation was performed.


## 2026-12-31 — Production startup and audit-verification hardening

### Additional audit findings and corrections

- Production configuration allowed `GLRCHAIN_CREATE_SCHEMA_ON_STARTUP=true` to invoke SQLAlchemy `create_all`, despite the deployment contract requiring reviewed Alembic migrations. Production startup now rejects this flag; local/test schema creation remains available.
- Production database configuration required a URL but did not reject an explicitly configured SQLite URL. Production now requires PostgreSQL through the asynchronous `asyncpg` driver; SQLite remains available for development and tests.
- Audit-chain verification previously read the full event list and then the singleton head without locking the head. Under PostgreSQL READ COMMITTED, a concurrent append could commit between those statements and make verification compare different committed states. Verification now acquires a shared row lock on the head before reading events; normal appends acquire an exclusive row lock on the same head, preventing that read/write race. Missing head state now returns `audit_head_missing` even when the event list is empty.

### Regression coverage

- Added tests proving production refuses schema auto-creation and SQLite database configuration.
- Added a test that removes the audit head and confirms verification fails closed, then restores the head in a `finally` block so later tests remain isolated.
- Full PR CI and the aggregate `required-quality-gates` must pass on the new exact head before these fixes are considered verified.


## 2026-12-31 — Deployment workflow supply-chain and gate review

### Corrections

- Pinned the Cloud Run workflow's `actions/checkout`, Google OIDC auth and Google Cloud SDK setup references to full commit SHAs corresponding to their reviewed release tags.
- The prior Render workflow referenced `render-examples/action-deploy@v1`; a live lookup of that public repository and ref returned 404, so its action provenance could not be verified. Replaced that dependency with Render's documented HTTPS API `POST /v1/services/{serviceId}/deploys`, sending the current `GITHUB_SHA` and no-cache-clear setting. This keeps the workflow's scope limited to the selected commit and removes that unverifiable third-party action.
- Added the `production` GitHub Environment and explicit secret checks to the Render workflow. The repository owner must configure required reviewers on that environment; the YAML reference alone does not prove an approval rule is active.
- Both deploy workflows remain manual-dispatch-only, gated to `main` and an explicit boolean confirmation. Neither workflow was dispatched. The Render request is based on the official API reference: https://api-docs.render.com/reference/create-deploy.

### Verification state

- The preceding full CI run [52962780128](https://github.com/Berima1/glrchain-backend/actions/runs/52962780128) completed successfully on exact SHA `c3ffe5ea0d36bd6719b67ea0a90e63138ec8604a`, including all eight jobs and `required-quality-gates`.
- The pip-BOM diagnostic now actually executed and reported `/usr/local/lib/python3.11/site-packages/pip/_vendor/bom.cdx.json` containing the stale `setuptools@70.3.0` component. The installed setuptools distribution was `84.2.1`; the Trivy gate reported zero HIGH/CRITICAL findings with only that exact BOM file skipped.
- The two CodeQL log-injection review conversations were made outdated by the code fix and were then resolved after CodeQL and regression tests passed.
- This deployment-workflow/documentation commit requires a new complete CI run on its own exact head SHA. No merge, deploy, billing change, or production data operation was performed.
