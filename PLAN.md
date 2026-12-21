# Forgetful Me — project plan

Updated: **2026-10-11 10:26, Indian/Maldives (UTC+05:00)**.

## Confirmed purpose

Collect browsing history across browsers/devices, retain useful captured information centrally, and make it searchable and usable in a stack-owned Obsidian vault. Initial use is local; the confirmed later destination is a permanent server receiving data from multiple devices. Imported personal notes and archived/generated content retain distinct evidence permissions.

## Implemented architecture

FastAPI/Python webapp behind Caddy, PostgreSQL 17, shared captured-content storage and a stack-owned vault. The shared app image runs web, capture worker, wiki-worker, library-worker and scheduler roles. Browser history import/ingestion, vault ZIP import, history/capture exports, public-page extraction, configurable AI providers, local section search, scoped questions, revision citations, metadata/health tools and project workflows are implemented. Markdown originals and selected local PDFs are searchable without AI; OCR is disabled.

The Obsidian desktop shares the stack vault and has its own configuration volume behind authenticated gateway routing. The reference host vault is separate. Optional Archive Desk has its own browser/export state; saved-state runtime recovery is tested, while interactive/provenance acceptance remains; optional MinerU/GPU parsing is a template, not a tested extraction capability. Honcho services visible on the host are outside this upgrade.

Local indexing remains independently enabled by default; download/history exports inherit automation unless explicitly overridden. AI processing requires both provider settings and ingestion permission. Reviewed notes, provenance, evidence exclusions and protected publication are product constraints, not optional release details.

## Current upgrade ownership

- [UPGRADE_PLAN.md](UPGRADE_PLAN.md): current baseline, remaining delivery priorities/dependencies and acceptance criteria.
- [UPGRADE_CHECKLIST.md](UPGRADE_CHECKLIST.md): single resumable execution checkpoint and evidence-backed completion boxes.
- [AI_AGENT_HANDOFF.md](AI_AGENT_HANDOFF.md): next action, entry points and agent constraints.
- [WORKLOG.md](WORKLOG.md): immutable chronological delivery/attempt evidence and historical decisions.
- [README.md](README.md): installation and operator guidance.

Committed baseline is `20e42cc`; the current upgrade delivery is uncommitted and its exact tested app image is deployed. Eight of nine original milestones retain their recorded acceptance; answer quality has declared synthetic acceptance, while security/release/recovery remains partial. UP-01/02/05 are complete within their recorded scope; UP-06 meets measured targets. Five app roles and the accepted standalone crawler run healthy; original notes and settings are preserved. Candidate crawler release awaits approved advisory/source/build review. Quiesced/encrypted local and copied-state companion restores passed bounded tests; off-host and interactive recovery remain. Structured outcomes, conditional schema, search vectors and independent race-safe PDF scheduling are deployed. The final profile passes held-out synthetic quality; broader corpus quality is not certified. AI remains paused. See the checklist for exact images/evidence and remaining UP-03–07 gates.

## Confirmed later destination and open decisions

Before server migration, validate HTTPS/gateway access, device identities/pairing/revocation, offline batching/idempotence, chosen Chrome/Safari platform coverage, portable backups and original key/config recovery. Audit the implemented ingestion contract before treating early API proposals as missing. Protected authenticated page capture is separate from public server-side fetching; history metadata does not recreate historical page content.

External/local vault synchronization, OCR, semantic retrieval, optional GPU resources/MinerU, object storage, revision cleanup and automatic Markdown backlink editing require separate scope/resource/privacy decisions. None should weaken existing citations, evidence permission, review protection or retention.

Earlier architecture proposals and incomplete-state notes are historical in Git/WORKLOG.md. Future updates should change this concise current plan and link delivery evidence rather than append competing status summaries.
