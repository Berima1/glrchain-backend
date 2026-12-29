# GLRChain Architecture Decision Log

This is a living decision record. New material architecture decisions should be added with date, context, options, decision, consequences and review owner.

## ADR-001 — Keep changes on a review branch

**Date:** 2026-10-25  
**Status:** Adopted

**Context:** GLRChain is a national-project candidate and must be reviewable. Changes made directly to the default branch would make rollback and independent review harder.

**Decision:** Use `foundation/production-hardening-2026-10` and a pull request for the initial hardening pass. Do not merge or deploy automatically from this working branch.

**Consequences:** The project owner can review the diff and CI evidence before approving a merge. Production deployment must be a separate, explicitly approved action.

## ADR-002 — Fail closed for production dependencies

**Date:** 2026-10-25  
**Status:** Adopted

**Context:** Silent fallback to a local SQLite file, generated encryption key, mock storage, or fabricated alert can make a cloud service appear healthy while losing persistence or misrepresenting evidence.

**Decision:** Production must require explicit database and persistent secret configuration. Missing private evidence storage must prevent evidence operations instead of writing files to ephemeral local disk. Non-operational satellite and blockchain features must not return fake success.

**Consequences:** Some routes will return an error or remain unavailable until real dependencies are provisioned. This is intentional and safer than simulated success.

## ADR-003 — Relational database remains the current system of record

**Date:** 2026-10-25  
**Status:** Superseded by ADR-006 (2026-12-29)

**Context:** The existing API foundation uses SQLAlchemy models and Alembic migrations. The project owner had access to Google Cloud and mentioned Firebase/Firestore as a possible service.

**Original decision:** Keep the current relational model and migration path for the foundation. Do not silently replace it with Firestore. Evaluate Firestore separately only if a documented requirement justifies it.

**Original consequences:** Managed PostgreSQL was expected to be the database for staging/production until a reviewed decision changed it. Google Cloud Storage was for evidence objects, not the relational case metadata.

## ADR-004 — Satellite detections are decision support, not legal findings

**Date:** 2026-10-25  
**Status:** Adopted

**Context:** Satellite change can be caused by agriculture, river movement, logging, fire, construction, clouds, shadows or other non-mining activity. A false positive can harm communities and undermine trust.

**Decision:** The pipeline must output candidate observations with provenance and uncertainty. Authorized human review is required before an alert is treated as a finding.

**Consequences:** Model validation, reviewer rationale and audit events are mandatory for operational detection.

## ADR-005 — Evidence integrity requires more than a hash or blockchain event

**Date:** 2026-10-25  
**Status:** Adopted

**Context:** A SHA-256 digest can detect byte changes when compared with a trusted recorded digest, but does not prove who collected a file, when it was collected, or whether the original observation was truthful. A blockchain event alone does not establish those facts.

**Decision:** Build a chain of custody containing identity, timestamps, provenance, hash, object version, access history, processing versions and reviewer actions. Blockchain anchoring is a later independent layer, not a substitute for secure storage and audit controls.

**Consequences:** Anchoring remains non-operational until the contract/network and verification workflow are deployed and independently tested.

## ADR-006 — Firebase Authentication and Firestore Standard become the operational application platform

**Date:** 2026-12-29  
**Status:** Adopted for migration design; implementation and cutover pending

**Context:** The project owner created the dedicated Firebase/Google Cloud project `glrchain` (project number `1077752019709`), created its default Firestore database in Standard / Native mode in `africa-south1`, reviewed production-mode deny-all Firestore Rules, and enabled Email/Password Authentication. The owner explicitly selected Firebase/Firestore as the target for GLRChain's application data.

**Decision:**
- Use Firebase Authentication for user identity and Firestore Standard / Native mode as the target primary store for operational profiles, reports, workflow state, evidence metadata and application audit events.
- Keep FastAPI as the trusted server-side authorization and business-logic boundary. Application clients do not receive direct Firestore read/write access in the initial architecture.
- Keep raw evidence and large geospatial artefacts in private Google Cloud Storage. Firestore stores only references and verified metadata.
- Treat geospatial processing/query requirements separately. Firestore is not a replacement for raster processing or full PostGIS-style spatial operations.
- Preserve the existing SQL/Alembic implementation until the Firestore adapter, emulator tests, migration tooling, rollback and release gates are complete. Do not dual-write live records to two databases.
- Do not upgrade billing or provision additional paid resources without explicit owner approval.

**Consequences:**
- The PostgreSQL architecture in ADR-003 and the current Cloud Run workflow are not the target deployment design. The Cloud Run workflow currently expects Cloud SQL/Alembic and must not be used for a Firestore release until separately updated and reviewed.
- Firestore Security Rules deny all client access. Firebase Admin/server SDK access bypasses Rules, so service-account IAM is a critical security boundary.
- Existing SQL integer IDs, relational uniqueness constraints, foreign keys, account records, encrypted fields and audit history require an explicit mapping and staged migration plan.
- A single Firestore audit-head document can serialize a low-volume hash chain but may contend at higher write rates; performance and independent audit retention must be demonstrated.
- The selected database location is fixed. The project must review applicable Ghanaian data-residency, institutional, retention and cross-border processing requirements before sensitive live records are stored.
- The GLRChain console showed Spark / No-cost and scheduled backups disabled. Billing for this specific project remains unverified despite the owner's statement that a paid plan is available.

**Review owner:** GLRChain project owner.  
**Implementation plan:** [Firestore Migration Plan](FIRESTORE_MIGRATION_PLAN.md).
