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

## 2026-12-29 — Firebase project setup and Firestore migration decision

### Console configuration confirmed from owner-provided screenshots

- Dedicated Firebase/Google Cloud project: `glrchain` (project number `1077752019709`).
- Created Firestore Standard / Native-mode `(default)` database in `africa-south1` (Johannesburg).
- Selected production-mode security rules; the visible rules deny all client reads and writes.
- Enabled Firebase Email/Password sign-in; passwordless email link remains disabled.
- Reviewed verification, password-reset and email-change templates; configured sender display name as `GLRChain` and retained Firebase-managed sending.
- Configured password policy for enforced 12-character minimum with uppercase, lowercase and numeric characters; special character is not required.
- Authorized domains shown: `localhost`, `glrchain.firebaseapp.com`, `glrchain.web.app`.
- SMTP, SMS MFA, blocking functions and user activity logging were not enabled.
- Scheduled Firestore backups were not enabled; console stated Blaze is required. Console also displayed Spark / No-cost for this project, so billing status for `glrchain` remains unverified despite the owner's statement that a paid plan is available.
- Firestore database was empty at the time of the screenshot. No collections, test records, evidence files or production data were added.

### Repository work on review branch

- Created branch `architecture/firestore-migration-2026-12-29` from foundation PR head `b79f09bd854baf7dd1d6ae4b54b056c16f624321`; the original foundation branch and `main` were left unchanged.
- Added `docs/FIRESTORE_MIGRATION_PLAN.md` to describe the target architecture, collection model, indexes, authorization boundary, IAM, audit-chain considerations, evidence-storage compensation, legacy data reconciliation, backup requirements, rollout stages and acceptance criteria.
- Added ADR-006 to `docs/DECISION_LOG.md`, superseding the provisional PostgreSQL-primary ADR-003 for the target application-data architecture.
- Added the migration plan to `docs/README.md`.
- Updated `app/routes/auth.py` to require a non-empty email and `email_verified == true` for Firebase provisioning and Firebase-authenticated API access. Firebase ID-token verification continues to check revocation.
- Updated `tests/test_firebase_auth.py` to cover verified email, rejected unverified email, missing verification claim, user provisioning, idempotent retry and disabled password login.

### Current implementation boundary

- Firestore is provisioned but not integrated into application code yet.
- SQLAlchemy/PostgreSQL and Alembic remain the current repository persistence implementation until a Firestore adapter, emulator suite, migration tooling and rollback process are implemented and accepted.
- Cloud Storage remains the proposed private evidence-byte store; Firestore will hold metadata and references, not raw files.
- The existing Cloud Run deployment workflow still targets Cloud SQL and Alembic and must not be used for a Firestore release without a separately reviewed redesign.
- A Firestore global audit-head transaction could serialize low-volume writes but may contend at higher volume; this requires concurrency/load tests and independent audit export/retention.
- Full GIS/raster operations are not provided by Firestore. Geospatial storage/query needs must be resolved separately; large imagery/raster/GeoJSON artefacts remain in object storage.
- No actual project credentials, service-account keys or secrets were placed in GitHub or chat.
- No billing upgrade, new cloud deployment, data import, database collection write, PR merge or production cutover was performed.

### Validation still required

The new verified-email change and tests have not yet been verified by CI at the latest branch head. PR #2 targets the foundation branch, while the current CI workflow only runs pull-request checks when the base branch is `main`; therefore no automatic CI run was created for this stacked PR. The CI trigger must be deliberately extended or an equivalent validation run must be arranged before claiming success. Do not treat the earlier PR #1 green run as validation of these changes.
