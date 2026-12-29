# GLRChain Architecture

**Status:** Firestore target architecture approved for migration design; current application code still uses SQLAlchemy/PostgreSQL until the migration is implemented and accepted.  
**Authoritative repository:** `Berima1/glrchain-backend`  
**Decision:** ADR-006 in [DECISION_LOG.md](DECISION_LOG.md) supersedes the provisional PostgreSQL-primary ADR-003.

## 1. Service boundaries

Use each service for a clear purpose:

- **Firebase Authentication:** client sign-in and identity. The API verifies Firebase ID tokens server-side, checks revocation, requires verified email for the currently enabled Email/Password provider, then resolves the Firebase UID to a GLRChain profile. Firebase identity does not itself grant GLRChain staff roles. See [Firebase ID-token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens).
- **FastAPI API:** trusted server-side boundary for authentication checks, current profile/role lookup, authorization, validation, report and evidence workflows, audit append, rate limiting and administrative operations. Clients must not write sensitive application records directly to Firestore.
- **Cloud Firestore Standard / Native mode:** target primary store for operational application profiles, reports, workflow state, evidence metadata and application audit events. The dedicated project database is `glrchain/(default)` in `africa-south1`. Firestore is provisioned, but no Firestore repository adapter is implemented yet.
- **Private Google Cloud Storage bucket:** raw evidence objects and large derived geospatial artefacts. Store object references, generation, size, media type, provenance and digest in Firestore—not the raw files or public object URLs.
- **Cloud Run service:** intended stateless HTTPS API host, subject to separate project billing, region, service identity and deployment approval. The existing deployment workflow still targets Cloud SQL/Alembic and is not a Firestore deployment workflow.
- **Secret Manager / workload identity:** persistent report encryption keys and runtime configuration; use application default credentials / service identity rather than service-account JSON keys embedded in a client, repository or phone. Pin and review secret versions.
- **Cloud Logging / independent retention:** operational and security records. Export audit/security records to a separately administered retention boundary for independent assurance.
- **Geospatial processing and spatial query:** keep satellite rasters, large masks and large GeoJSON in object storage. Firestore is not a raster engine or a full PostGIS replacement. If parcel geometry, spatial joins, topology or large polygon queries are required, separately assess a purpose-built spatial store/processor and define one authoritative ownership boundary before provisioning it.

## 2. Current implementation versus target

### Current repository implementation (foundation branch)

- Async SQLAlchemy engine/session and relational models are still in use.
- Alembic revisions currently define users, reports, evidence metadata, audit events and Firebase UID mapping.
- Firebase Authentication tokens are verified by the Admin SDK with revocation checking; user profiles and roles are still loaded from SQL.
- Evidence bytes are handled by the Google Cloud Storage client; metadata is written to SQL.
- The current audit chain uses a relational singleton audit-head row and `SELECT ... FOR UPDATE`.
- Current CI still uses PostgreSQL/PostGIS and Alembic.

### Target after migration acceptance

- Firestore becomes the system of record for operational application profiles, reports, workflow state, evidence metadata and application audit events.
- FastAPI remains the only intended application data-access path.
- Firestore client Security Rules remain deny-all while client direct access is not an approved requirement.
- Private Cloud Storage continues to hold evidence bytes and large geospatial artefacts.
- Any residual spatial database or processing service is limited to explicitly justified geospatial functions; it must not become a conflicting writable copy of operational reports or users.

See [Firestore Migration Plan](FIRESTORE_MIGRATION_PLAN.md) for the proposed collections, queries/indexes, transaction patterns, identity and legacy data mapping, staged rollout and acceptance gates.

## 3. Authentication and request flow

1. A client signs in through Firebase Authentication and sends a Firebase ID token over HTTPS.
2. The API verifies the token, including revocation checking, and requires `email_verified == true` for the currently enabled Email/Password provider.
3. The API resolves the Firebase UID to a server-managed GLRChain profile and loads the current role and account status from the authoritative application store.
4. Public profile provisioning can create only an ordinary `user` role. Administrative or validator roles require a controlled, separately audited process.
5. The API authorizes the requested report/evidence operation against the current profile and resource ownership.
6. Firestore access from the server uses Google Application Default Credentials and least-privilege IAM. Firebase Admin/server libraries bypass Firestore Security Rules; the rules themselves are not an IAM substitute. See [Firestore server client libraries](https://firebase.google.com/docs/firestore/client/libraries).

The verified-email guard has been added to the Firebase auth path in the migration review branch; it is not yet merged. Future sign-in providers without an email claim require an explicit policy decision before enabling them.

## 4. Report and evidence flow

1. Validate and authorize the report submission.
2. Encrypt sensitive report description and location fields using the configured, persistent encryption key and record the key version.
3. Write the report and its audit event atomically in the authoritative application store.
4. For evidence, validate file signature and size, calculate SHA-256, and upload the bytes to a private Cloud Storage object using a create-only generation precondition.
5. Persist evidence metadata (including object generation, digest, size, media type, uploader and parent report) with its audit event.
6. Because Cloud Storage and Firestore do not share a distributed transaction, implement compensating deletion of the exact uploaded generation if metadata/audit persistence fails, plus a monitored orphan-reconciliation process.
7. On download, authorize access, retrieve the expected object generation, recompute SHA-256, reject mismatches, log the access event, and return an attachment with `no-store` and `nosniff` headers.

The current Cloud Storage integration and compensation behavior are implemented against SQL metadata. The equivalent Firestore adapter path remains to be implemented and tested with the Firestore Emulator and a real private staging bucket before migration acceptance.

## 5. Audit trail

The current SQL implementation uses a singleton `AuditHead` row, serializes appends with a row lock, and hashes canonical event payloads. It is tamper-evident, not immutable: an administrator able to rewrite all events and the head can rewrite the chain.

The Firestore migration plan proposes an atomic transaction that reads a head document, creates an event and updates the head with the associated record mutation. Firestore may retry transaction callbacks; callbacks must avoid network side effects and be safe to execute more than once. A single global head may become a contention point at higher write rates, so the initial design requires concurrency/load tests. Higher-throughput alternatives require partitioned chains and independently retained checkpoints.

Independent assurance requires export to a separately administered logging/retention system and regular verification. Do not describe the application hash chain, Firestore or blockchain anchoring as immutable without independent evidence.

## 6. Geospatial processing

1. Record satellite source/product ID, acquisition time, scene footprint, processing level, projection, source checksum, cloud/quality flags and licence/usage metadata.
2. Harmonize and align time-separated observations; reject misaligned or low-quality inputs.
3. Calculate documented optical/SAR change features. Inputs, outputs and algorithm version must be deterministic and reproducible.
4. Keep source rasters, masks and large geospatial artefacts in object storage, with metadata and provenance references in the application store.
5. Use a spatial database or specialist geospatial processing layer only where justified by real query requirements; do not force large polygon operations or raster data into Firestore documents.
6. Route candidate observations to authorized human review. Record reviewer, outcome, rationale, timestamps, evidence and escalation separately from model output.
7. Validate against a Ghana-relevant labelled dataset and publish false-positive/false-negative rates, coverage gaps and model version before operational use.

The offline Sentinel-2 L2A processing stage in `pipeline/eo_change.py` is an offline screening component tested with deterministic synthetic raster fixtures. It has not been validated on real Ghana imagery. Stack acquisition/preparation, durable worker orchestration, application-store candidate ingestion, Ghana-specific threshold calibration, accuracy evaluation and human review workflow remain outstanding. These outputs are surface-change candidates only, not determinations of galamsey or illegality.

Firestore geohash queries can support approximate point-radius lookup, but they return candidate matches that require distance filtering; they are not a substitute for full spatial joins/topology or raster processing. See [Firestore geo-query guidance](https://firebase.google.com/docs/firestore/solutions/geoqueries).

## 7. Deployment and data migration boundary

- Keep the current SQL/Alembic implementation available until Firestore adapter tests, import tooling, backup/restore and rollback rehearsal pass.
- Do not dual-write live report/user/evidence metadata independently to SQL and Firestore.
- Inventory the actual source environment; do not assume the Render/PostgreSQL instance contains records or that database rows prove evidence bytes still exist.
- If legacy data exists, take a protected backup, restore to isolated staging, map identities only through an approved proofing process, preserve encryption key versions, verify evidence hashes/object generations, preserve legacy audit history and rehearse an idempotent import.
- If the source is empty, record verified emptiness rather than inventing a migration.
- The existing `.github/workflows/deploy_cloud_run.yml` is Cloud SQL/PostgreSQL/Alembic-specific. Do not dispatch it for Firestore.
- Keep all changes on a review branch and pull request. No merge, production deployment, billing upgrade or data cutover without the owner's explicit approval.

Database location is fixed after creation. Before sensitive government or institutional records are stored in `africa-south1`, review applicable Ghanaian data-protection, institutional, cross-border processing and retention requirements.

## 8. Historical data boundary

The audit chain begins when the audit schema and application logging are introduced. Legacy report rows do not acquire authentic historical audit events retroactively. If an earlier deployment is migrated, record a clearly labelled baseline/import event and source manifest digest; preserve the historical audit gap explicitly. The migration plan details the process in [LEGACY_DATA_MIGRATION.md](LEGACY_DATA_MIGRATION.md).
