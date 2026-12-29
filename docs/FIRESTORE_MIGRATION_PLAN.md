# GLRChain Firestore Migration Plan

**Status:** Architecture decision and migration plan only. No application code in this document provisions new cloud services, imports live data, or changes the production runtime.  
**Date:** 2026-12-29  
**Repository:** `Berima1/glrchain-backend`  
**Target Firebase project:** `glrchain` (project number `1077752019709`)  
**Target database:** `(default)`, Firestore Standard / Native mode, `africa-south1` (Johannesburg)

## 1. Executive decision

Firestore Standard in Native mode is the approved target for GLRChain's **operational application records**. Firebase Authentication remains the identity provider. FastAPI remains the trusted server-side boundary for authorization, validation, report workflows, evidence operations and audit events. Private Google Cloud Storage remains the object store for original evidence files and large geospatial artefacts.

This supersedes the provisional PostgreSQL-as-primary-application-database direction in ADR-003. It does **not** mean that Firestore is a spatial database, an immutable ledger, or a replacement for the evidence object store.

The migration is staged and must not be treated as complete until the Firestore repository adapter, migration tooling, emulator tests, backup/restore procedure and release gates have passed.

## 2. Verified project configuration

The following facts were observed in the GLRChain Firebase Console during the 2026-12-29 setup:

| Item | Observed configuration |
|---|---|
| Firebase / Google Cloud project ID | `glrchain` |
| Project number | `1077752019709` |
| Firestore edition | Standard |
| Firestore mode | Native (Standard Core operations) |
| Database ID | `(default)` |
| Database location | `africa-south1` (Johannesburg) |
| Security rules | Production-mode deny-all: `allow read, write: if false` |
| Database content | Empty; no collections/documents existed in the console view |
| Authentication provider | Email/Password enabled |
| Email-link sign-in | Disabled |
| Password policy | Require enforcement; minimum 12 characters; uppercase, lowercase and numeric characters required; special character not required |
| Authorized domains shown | `localhost`, `glrchain.firebaseapp.com`, `glrchain.web.app` |
| SMTP | Disabled; Firebase-managed email delivery retained |
| SMS MFA / blocking functions / user activity logging | Not configured; console showed these advanced controls as upgrade-gated |
| Scheduled Firestore backups | Not enabled; console stated the Blaze pay-as-you-go plan is required |
| Billing plan visible in console | Spark / No-cost ($0/month) |

The owner previously stated that a paid Firebase plan was available, but the GLRChain project screen visibly showed the Spark plan. Treat billing as **unverified for this specific project** until the project billing page confirms an active billing account. Do not assume another project's billing arrangement applies to `glrchain`.

The database location cannot be changed after creation. Do not recreate or move the database as part of this migration. Before any sensitive government or institutional records are stored, the owner and relevant Ghanaian stakeholders must review data-residency, cross-border processing, retention and access obligations for storage in South Africa.

No collections, test records, evidence objects, backups or production data were created by the console setup steps.

## 3. Findings from the current code at the foundation PR head

Reviewed commit: `b79f09bd854baf7dd1d6ae4b54b056c16f624321`.

### Current persistence and identity

- `app/database.py` creates an async SQLAlchemy engine and session factory. Production requires `DATABASE_URL`; local SQLite is restricted to development/test.
- `app/models.py` defines relational `User`, `Report`, `EvidenceRecord`, `AuditHead` and `AuditEvent` models. User and report primary keys are integer-based; reports/evidence/audit rows use foreign keys.
- Alembic revisions `0001` through `0005` create and evolve the relational schema.
- Firebase ID-token verification already uses the Firebase Admin SDK with revocation checking. User roles and profiles are still read from SQL.
- The original Firebase provisioning and authenticated-request path did not enforce the token's `email_verified` claim. The migration branch adds an explicit verified-email guard and negative tests before allowing provisioning or protected API access.
- The current username uniqueness guarantee comes from a SQL unique constraint. Firestore does not provide relational unique constraints; the new adapter must reserve normalized usernames transactionally.
- The current initial-admin bootstrap command writes to SQL. It must be redesigned for Firestore rather than reused unchanged.

### Evidence and audit

- Evidence bytes are already uploaded through the Google Cloud Storage Python client, not stored in SQL or Firestore. The flow uses private bucket objects, content-signature checks, a 20 MiB cap, SHA-256 metadata and a create-only generation precondition.
- Evidence metadata is currently written to SQL. The GCS upload and metadata transaction are not one distributed atomic operation; the current code attempts compensating deletion if the metadata commit fails.
- Audit events currently form a relational hash chain. A singleton `AuditHead` row is locked with `SELECT ... FOR UPDATE` while appending. The documentation correctly states that this is tamper-evident, not immutable.
- The current Cloud Run workflow still expects Cloud SQL, PostgreSQL connection secrets and Alembic migrations. It is **not** a Firestore deployment workflow and must not be dispatched for the new architecture until it is deliberately redesigned and reviewed.

These are repository findings; they do not prove that a live Render database, GCS bucket or Cloud Run service contains valid production records. The existing source environment and any data it contains still need to be inventoried.

## 4. Target service boundaries

| Service | Responsibility | Boundary |
|---|---|---|
| Firebase Authentication | Email/password identity, verification and password recovery | Supplies a Firebase ID token; it does not assign GLRChain staff roles |
| FastAPI API | Input validation, current account state, authorization, business rules, report/evidence workflow, audit append | The only intended application path to Firestore and private evidence objects |
| Cloud Firestore Standard | Operational profiles, reports, workflow state, evidence metadata and audit events | Server-side access through the Firestore Admin/server SDK; client rules remain deny-all |
| Private Cloud Storage | Original evidence bytes, derived imagery, raster/GeoJSON artefacts and manifests | Private bucket IAM; no public object URLs; API authorizes downloads and verifies digests |
| Cloud Run | Possible future API hosting | Not provisioned by this plan; select region, service identity and cost only through a separately approved deployment task |
| Geospatial processing | Raster processing and candidate-observation generation | Keep large rasters and large geometries out of Firestore; choose a spatial query engine separately if/when required |

Firestore geohash patterns can support approximate point-radius lookup, but they produce false positives that require filtering and additional reads. They are not equivalent to PostGIS polygon operations, spatial joins, topology, raster processing or authoritative parcel geometry. GLRChain must not claim that migration to Firestore completes geospatial capabilities. See the official [Firestore geo-query guidance](https://firebase.google.com/docs/firestore/solutions/geoqueries).

## 5. Proposed Firestore collection model

This is the initial application data contract for implementation and review. Field names can be finalized against API query tests before any live import.

### `users/{firebase_uid}`

Server-managed profile keyed by the Firebase UID.

Expected fields:
- `uid`: same as the document ID.
- `username` and `username_normalized`.
- `email` and `email_verified`: copied from the verified Firebase identity; never accepted as proof from a client request body.
- `role`: server-controlled only; ordinary provisioning always creates `user`.
- `status`: explicit account lifecycle state such as `active`, `disabled` or `pending_review`.
- `created_at`, `updated_at`: server-generated UTC timestamps.
- `legacy_user_id`: nullable migration reference; not an authorization identity.

### `usernames/{normalized_username}`

A unique username reservation document containing the owning Firebase UID and reservation timestamp. Create this document and `users/{uid}` in one Firestore transaction. A conflict must fail closed; do not use a query-then-write sequence as a substitute for uniqueness.

### `reports/{report_id}`

Use a random UUID or Firestore-generated scattered identifier, not a monotonically increasing integer.

Expected fields:
- `created_by_uid`, `reporter_display`.
- `status`, `created_at`, `updated_at`.
- `description_ciphertext`, `description_key_version`.
- `location_ciphertext`, `location_key_version`.
- `assigned_to_uid` when an assignment workflow is implemented.
- `legacy_report_id` when imported from the SQL source.
- Any review decision and rationale must be separately authorized and audited.

Do not store plaintext sensitive descriptions or precise coordinates merely to make a query convenient. If a future authorized workflow needs location search, design and threat-model the required indexable location representation separately.

### `evidence/{evidence_id}`

Metadata only; the original bytes remain in the private Cloud Storage bucket.

Expected fields:
- `report_id`, `uploaded_by_uid`.
- `bucket`, `object_name`, `object_generation`.
- `sha256`, `size_bytes`, `content_type`, `original_filename`.
- `created_at`, claimed capture time/source, and provenance fields where known.
- `legacy_evidence_id` when imported.

Never place evidence file bytes, large raster arrays, or large GeoJSON documents inside a Firestore document.

### `audit_events/{event_id}` and `audit_heads/global`

Audit events are append-only by application policy and written only by the backend.

Each event should contain:
- `event_id`, `actor_uid`, `action`, `object_type`, `object_id`.
- `outcome`, `created_at`, `correlation_id`, minimal safe `details`.
- `sequence`, `previous_hash`, `event_hash`.

The head document contains `last_sequence`, `last_hash` and `updated_at`. For the first implementation, an append transaction reads the head, creates the event and updates the head atomically with the relevant record mutation. Generate stable event IDs/timestamps before entering a transaction callback. Firestore may retry a transaction callback after contention, so callbacks must be deterministic and must not perform network calls, send email or mutate external state. See [Firestore transactions](https://firebase.google.com/docs/firestore/manage-data/transactions).

A single global head serializes writes and can become a contention point at higher throughput. It must be load-tested at the intended initial rate. Do not claim it scales without limit. A higher-volume design may need partitioned hash chains plus independently retained aggregate checkpoints and external audit export. The chain remains tamper-evident, not immutable, until independently controlled retention and verification are implemented.

### Future collections

- `role_change_requests/{request_id}`: proposed controlled workflow for privileged role changes, with requester, target, old/new role, justification, approvals and outcome. A requester must not approve their own privilege change. Until this workflow is implemented, privileged changes remain controlled administrative operations with documented approval and audit.
- `satellite_candidates/{candidate_id}`: metadata and provenance for a candidate observation only. Large source imagery, masks and GeoJSON remain in object storage. A candidate is not a legal finding.
- `idempotency_records/{request_key}`: optional server-side request deduplication records for operations where retries must not create duplicate reports or evidence receipts.

## 6. Query and index contract

Queries must be derived from implemented API endpoints and tested against the Firestore Emulator. Initial expected query shapes include:

| Collection | Query shape | Expected composite index |
|---|---|---|
| reports | `created_by_uid == uid`, ordered by `created_at DESC` | `created_by_uid ASC, created_at DESC` |
| reports | `created_by_uid == uid AND status == value`, ordered by `created_at DESC` | `created_by_uid ASC, status ASC, created_at DESC` |
| reports | `status == value`, ordered by `created_at DESC` for authorized reviewers | `status ASC, created_at DESC` |
| reports | `assigned_to_uid == uid AND status == value`, ordered by `created_at DESC` | `assigned_to_uid ASC, status ASC, created_at DESC` |
| evidence | `report_id == id`, ordered by `created_at DESC` | `report_id ASC, created_at DESC` |
| audit_events | `object_type == type AND object_id == id`, ordered by `created_at DESC` | `object_type ASC, object_id ASC, created_at DESC` |

The final `firestore.indexes.json` must be based on tests of real query shapes, not only this proposal. Use cursor pagination (`start_after`) rather than offsets. Exempt large ciphertext and non-queryable detail fields from indexing to reduce index fanout and avoid accidentally indexing sensitive values. Do not add indexes for fields that are not queried.

## 7. Authentication, authorization and IAM

1. Clients sign in using Firebase Authentication and send the Firebase ID token to FastAPI over HTTPS.
2. FastAPI verifies the token using Firebase Admin SDK, with revocation checking enabled.
3. For the currently enabled Email/Password provider, API access and profile provisioning require `email_verified == true` and a non-empty verified email claim. The code guard is added in this architecture branch and must pass its CI tests.
4. FastAPI loads the current server-managed profile and role for every protected request. Do not trust role claims, usernames, report ownership or privilege flags supplied in the request body.
5. Public provisioning can create only the ordinary `user` role. Administrator/validator grants require the controlled administrative process and audit.
6. Keep Firestore Security Rules deny-all while all application reads/writes pass through FastAPI. Do not open direct client writes to make the frontend work.
7. Firebase Admin/server SDKs bypass Firestore Security Rules. Therefore, the API runtime's Google Cloud service identity must use Application Default Credentials/workload identity and least-privilege IAM. Do not embed service-account JSON keys in the repository, frontend or phone.
8. Add API-level rate limiting and abuse controls for registration/provisioning, report creation and evidence upload; Firebase's sign-up quota does not replace backend rate limiting.
9. Test disabled/revoked accounts, unverified email, missing profile, suspended profile, role escalation, cross-user report/evidence access and privileged operations.

Official references: [Firebase ID-token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens), [Firestore server client libraries and IAM](https://firebase.google.com/docs/firestore/client/libraries), and [Firestore Security Rules](https://firebase.google.com/docs/firestore/security/get-started).

## 8. Evidence upload transaction boundary

Firestore and Cloud Storage do not share a distributed transaction.

The implementation must therefore preserve an explicit compensation workflow:

1. Authorize the user against the report.
2. Validate byte size and file signature; compute SHA-256 on the server.
3. Upload bytes to a private bucket using a create-only generation precondition.
4. Capture the resulting object generation.
5. In a Firestore transaction, create evidence metadata and append the audit event.
6. If the Firestore transaction fails, attempt to delete only the exact uploaded object generation. Do not delete a replacement object.
7. If compensation fails, record a safe operational error and provide an orphan-reconciliation process. Do not return an evidence receipt until metadata and audit writes have committed.
8. On download, verify the stored object generation and recompute SHA-256 before returning the file as an attachment with no-store/nosniff headers.

## 9. Legacy identity and data migration rules

No live source database has been inspected or exported as part of this plan. First determine whether the existing Render/PostgreSQL environment contains data that must be retained.

If data exists:

- Take a protected backup and restore it to an isolated staging database before testing any import.
- Record schema revision, per-table counts, source snapshot identity/time and a SHA-256 manifest.
- Preserve the old database and keys until counts, decryption, evidence reconciliation and rollback are verified.
- Map an existing SQL user to a Firebase UID only with an explicitly verified identity mapping. Do not match by username or email alone.
- Local-only accounts without Firebase UIDs must go through an approved account-linking or re-enrollment process. Do not assume their existing password hashes can be imported into Firebase Auth without an algorithm-compatible, tested procedure.
- Preserve report/evidence IDs in a migration map. Firestore document IDs are strings; changing the current integer API IDs is a client compatibility change and must be versioned or supported through a deliberate compatibility layer.
- Decrypt and verify historical report fields using the correct historical key version in staging. Re-encrypt plaintext legacy locations and any fields selected for key rotation before import. Never write decrypted sensitive values to logs or migration manifests.
- Reconcile each evidence metadata record to actual object bytes and verify SHA-256 and object generation. Missing or mismatched evidence is quarantined, not marked valid.
- Preserve the legacy audit chain in a separate `legacy_audit_events` archive/collection with its original hash inputs and hashes. Verify it using the old algorithm before import. Start the new chain with a clearly labelled migration-baseline event that records the source snapshot and legacy chain head; do not fabricate historical actors, timestamps or actions.
- Make the import tool idempotent. A repeated run must detect already-imported records and refuse conflicting content rather than silently overwrite it.

If the source is verified empty, record that fact with the inspected environment, time and evidence; do not invent a migration task for nonexistent records.

## 10. Delivery sequence and stop conditions

### Phase A — Architecture and contracts
- Adopt this ADR and finalize collection/field/query contracts.
- Decide whether public citizen self-registration is allowed and define staff onboarding separately.
- Define API response compatibility for existing integer report IDs.
- Define the geospatial storage/query boundary.
- Confirm billing and the approved operating budget for this specific project.

### Phase B — Firestore adapter and emulator tests
- Add a Firestore repository/client abstraction; remove SQL assumptions only behind tested interfaces.
- Add the Firestore Emulator to development/CI configuration.
- Add deny-all rules as a repository-managed rules file and test that unauthenticated and client SDK reads/writes are denied.
- Add integration tests for Firestore repositories, transactions, indexes, role checks, cursor pagination and error handling.
- Keep the existing SQL path available during implementation; do not dual-write live records to two independent systems.

### Phase C — API migration
- Migrate user/profile, report, evidence-metadata and audit repository functions.
- Rework bootstrap-admin for Firestore with explicit approved UID, verified email, no-existing-admin check, one-time guard and audit event.
- Preserve the FastAPI authorization boundary and encryption versions.
- Add request idempotency and rate limits; test upload compensation and orphan reconciliation.

### Phase D — Staging data rehearsal
- Inventory the actual source environment and decide whether legacy data exists.
- Restore a source backup to isolated staging and rehearse the import.
- Validate counts, identity mapping, encryption/decryption, evidence digests/generations, audit verification and repeat-run idempotency.
- Verify Firestore indexes and run performance/concurrency tests.

### Phase E — Approved cutover
- Freeze source writes and create a final protected snapshot.
- Import and reconcile the final dataset.
- Run authentication, owner/role isolation, report CRUD, evidence upload/download/hash, audit verification, health and restore checks.
- Obtain explicit owner approval for the exact commit and target environment.
- Switch traffic once; keep the old database/backup available for the approved rollback window.
- Remove Cloud SQL/Alembic runtime dependencies only after the rollback window closes and any separate geospatial database requirement is resolved.

**Stop conditions:** unknown source data; missing encryption keys; failed decryption; incomplete identity mapping; missing/mismatched evidence bytes; unverified audit chain; missing Firestore index; test or CI failure; unreviewed cost/billing change; or missing owner approval.

## 11. Backup, billing and production boundary

The current console showed Spark and disabled scheduled backups. Do not upgrade the project or enable a paid service without explicit owner approval and a cost explanation.

Before any live case/evidence is written, require:
- A confirmed billing plan and cost controls for this project.
- A documented backup/export procedure and successful restore drill.
- A separately controlled backup destination and tested access restrictions.
- Approved retention, legal-hold, deletion and disaster-recovery policies.
- Defined recovery point and recovery time objectives.
- Evidence that exports, backups and storage costs are understood.

Firestore managed export/import has its own billing and Cloud Storage requirements; it is not a free substitute for a backup plan. See [Firestore export/import](https://firebase.google.com/docs/firestore/manage-data/export-import) and [scheduled backups](https://firebase.google.com/docs/firestore/backups).

The existing `.github/workflows/deploy_cloud_run.yml` targets Cloud SQL/PostgreSQL and Alembic. It must not be run for a Firestore release. A separate reviewed change must update deployment inputs, identities, secrets, service region, health checks, backup/restore and rollback procedures for the Firestore architecture.

## 12. Acceptance criteria before Firestore becomes the live system of record

- [ ] Firestore adapter covers all application data paths; no route silently falls back to SQL/SQLite.
- [ ] Firestore Emulator tests pass in CI, including negative authorization cases.
- [ ] Verified-email enforcement, revocation, disabled-account and profile-status checks pass.
- [ ] No public client read/write path exists; deny-all Rules and least-privilege IAM are independently checked.
- [ ] Roles are server-managed and privileged changes are auditable.
- [ ] Report encryption and key-version compatibility are tested.
- [ ] Evidence upload/download, SHA-256 and object-generation checks pass against a real private staging bucket.
- [ ] Audit chain append, verification, tamper detection, concurrent append and independent export/retention are tested.
- [ ] Query indexes, cursor pagination, request idempotency, rate limiting and cost-sensitive index exemptions are tested.
- [ ] Backup/export and restore drill pass.
- [ ] Migration reconciliation and rollback rehearsal pass, if legacy data exists.
- [ ] Release gates are satisfied and the project owner approves the exact release commit.

## 13. Official technical references

- [Firestore editions](https://firebase.google.com/docs/firestore/editions)
- [Firestore server client libraries](https://firebase.google.com/docs/firestore/client/libraries)
- [Firestore Security Rules](https://firebase.google.com/docs/firestore/security/get-started)
- [Firestore transactions and batched writes](https://firebase.google.com/docs/firestore/manage-data/transactions)
- [Firestore best practices](https://firebase.google.com/docs/firestore/best-practices)
- [Firestore geo queries](https://firebase.google.com/docs/firestore/solutions/geoqueries)
- [Firebase Admin ID-token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens)
- [Firestore export/import](https://firebase.google.com/docs/firestore/manage-data/export-import)
