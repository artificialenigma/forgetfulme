# Forgetful Me upgrade plan

Updated: **2026-10-11 10:37, Indian/Maldives (UTC+05:00)**. Reviewed code, isolated-test definitions, delivery reports, Git and the running stack. This plan replaces the accumulated proposal/checkpoint text. Historical attempts and decisions remain in [WORKLOG.md](WORKLOG.md); progress belongs in [UPGRADE_CHECKLIST.md](UPGRADE_CHECKLIST.md).

## Where the project stands

The committed baseline is `20e42cc` on `main`. The October10–11 delivery is uncommitted and the exact tested app image is deployed. UP-01/02/05 are accepted within declared scope; UP-06 meets measured targets with cold-host/recovery follow-ups; UP-03/04/07 have partial deliveries and explicit remaining gates in the checklist. The original upgrade has **eight of nine workstreams complete against their recorded acceptance scope**. This is a milestone count, not an effort percentage or a claim that all operating risks are resolved.

| Workstream | Current status | Evidence |
|---|---|---|
| FM-01 Evidence scopes and immediate exclusion | Complete | `scripts/evidence_scope_test.py`, `app/evidence.py` |
| FM-02 Stable identity, revision citations and protected publication | Complete | [Recovery acceptance](reports/recovery-acceptance-2026-10-07.md), `scripts/publication_test.py`, `scripts/source_revision_test.py` |
| FM-03 Resilient indexing, observable jobs and recovery | Complete | Actual 1,000-note SIGKILL/restart fixture; `scripts/index_restart_test.py`, `scripts/worker_fairness_test.py` |
| FM-04 Metadata/code fidelity and multilingual matching | Complete | `scripts/metadata_test.py`, `app/library.py` (index version 4) |
| FM-05 Selected local PDF extraction and page citations | Complete | `scripts/pdf_extract_test.py`; bounded extraction, OCR disabled |
| FM-06 Explicit ingestion controls | Complete | `scripts/ingestion_policy_test.py`; site controls, backoff and queue actions |
| FM-07 Retrieval and answer quality | Scoped complete | [Current retrieval](reports/retrieval-upgrade-2026-10-10.json), deployed structured outcomes; conditional profile passes40 held-out invented cases. Broader corpus quality not certified |
| FM-08 Projects, research workflow and operator interfaces | Complete | `scripts/workflow_test.py`, [responsive UI review](reports/ui-review-2026-10-07.md) |
| FM-09 Security, release packaging and recovery | Partial | Tested releases/restores exist; remaining candidate/security/cross-version recovery gates below |

Completed foundations should be maintained, not implemented again. Evidence exclusions, revision citations, rename journals, conflict drafts, section diversification and selected PDF extraction already exist. OCR, semantic search and automatic Markdown backlink editing are optional expansions rather than missing acceptance of these delivered features.

## Current operation versus release evidence

Final post-deployment read-only verification passed all five app services' exact source/image/health checks, **1,201 original source hashes**, unchanged ingestion settings and **12 authenticated GETs**. Latest index job succeeded: **11,294 seen, zero changed, zero failed**. Counts evolve; original-source preservation is verified independently of generated/index changes. Automation is enabled and AI is disabled. When unset, local indexing defaults to enabled independently of automation; download/history-export controls inherit automation, and AI requires both AI settings and ingestion permission.

| Component | Current or last accepted identity | Observed state / remaining gate |
|---|---|---|
| App: web, worker, wiki-worker, library-worker, scheduler | `be53a8bcc9d1d` / `forgetfulme-test:5ff05f4295f4` | All healthy; 41 app files match. Full frozen run passed 23 scripts; real concurrency fixture passed separately. |
| Standalone Crawl4AI | `35eabc8e6da154` | Running healthy, `unless-stopped`; authenticated worker access passes. Original stop cause/intent remains unknown after sanitized normal-shutdown review. |
| New corrected crawler candidate | `3e099e0a5b4ab` | Tested, not deployed; Python 3.12.14 / Supervisor 4.3.0, Python 3.11 removed. Fresh scan outstanding. |
| Plain official crawler pull | `9021b3cb5c6f` | Extraction/restart passed; signed JWT without expiration accepted. Fails this project's acceptance; not deployed. |
| Database and scheduled backup | `5fab158ded334` | Healthy; new quiesced snapshot full forward restore passed. Historical Go/gosu findings remain unresolved. |
| Proxy | `d13915e628d36` | Running; prior auth/routing checks passed. No Docker health status claim. |
| Obsidian | Pinned accepted desktop image | Healthy accepted runtime; new candidate/copied-state/old-runtime restart passed. Interactive/plugin and security acceptance remain. |
| Archive Desk | Retained `a2b034a967e2` | Healthy; private local rollback filesystem image recovered. Saved-state old/candidate/old startup/restart passed; interactive/provenance/security gates remain. |

Full image identities and release limits are in [modern crawler delivery](reports/modern-crawler-delivery-2026-10-07.md), [new-base continuation](reports/new-base-crawler-continuation-2026-10-08.md) and [database/desktop checkpoint](reports/database-desktop-checkpoint-2026-10-07.md). Honcho services are separate from this upgrade scope. The crawler operation gap is closed. Healthy processes and function tests do not imply that candidate security or interactive companion release gates are cleared.

## Remaining deliveries, in order

| ID | Priority | Delivery | Prerequisite |
|---|---|---|---|
| UP-01 | P0 | Complete: deliberate crawler operation and sanitized diagnostics | Original stop cause remains unknown |
| UP-02 | P0 | Complete: stopped/modern preflight, idempotence and rollback | Disposable success/failure and shape tests passed |
| UP-03 | P1 | Review and deliver the exact new-base candidate | UP-02; scan authorization and exact-image evidence |
| UP-04 | P1 | Complete scoped recovery, desktop and archive compatibility | Matched protected backups and reproducible companion images |
| UP-05 | P1 | Explicit answer/abstention outcomes and measured quality | Synthetic outcome tests first; live evaluation only with authorization |
| UP-06 | P2 | Improve measured search/PDF latency and operator QA | Stable release; baseline measurements |
| UP-07 | Future | Server migration and device onboarding readiness | Recovery/release gates; selected platform/deployment decisions |

### UP-01 — Crawler operation and lifecycle

Delivered: accepted standalone crawler resumed, restart policy `unless-stopped`, worker health/bearer checks and sanitized operator dependency status. Normal shutdown markers were found; exit 0 and log markers do not establish who stopped it. Actual stop/start recovery passed. Keep standalone lifecycle ownership; avoid adding an optional Compose owner with duplicate aliases.

Acceptance:
- Record stop reason or unresolved evidence, intended policy, lifecycle owner and launch/config identity without printing secrets.
- Verify current worker DNS, crawler health, real worker bearer authentication and rejection without a token. Use synthetic extraction only in disposable services.
- Rehearse the chosen restart policy in isolation; distinguish intentional operator stop from engine restart. Show crawler unavailable/stale state in operator diagnostics.
- Preserve automation/AI/ingestion preferences and original notes. Do not interpret enabling the crawler as consent to enable AI.

### UP-02 — Modern-to-modern release safety

Delivered: read-only legacy/modern recognition, stopped config copying, unknown-shape refusal, worker/config/key/restart preservation, same-image idempotence, timestamped report and automatic rollback. Real stopped/running failure and modern success cases passed, plus read-only legacy/unknown preflight tests. Original accepted containers/images remain recoverable; legacy recognition does not certify a legacy runtime upgrade.

Acceptance:
- Add read-only preflight with known legacy and modern launch shapes; unknown mounts, networks and launch configuration fail safely before mutation.
- Read and preserve stopped-container configuration without implicitly starting it; retain original running/stopped and worker states on failure.
- Preserve strong service token, JWT key, operational config, network aliases, ports, ownership and accepted security defaults; never record credentials in public reports.
- Produce timestamped immutable, image-bound evidence. Add disposable modern-to-modern success, repeated invocation, startup failure and rollback cases, including credential/config and app-worker compatibility.
- After a rollout, verify exact image identity, health and actual authenticated worker access. Old accepted image/config remain recoverable. Do not rebuild after testing and call the new image tested.

### UP-03 — Candidate advisories and reproducible release

The corrected `3e099e0a5b4ab` candidate passed the full authentication/config/extraction/restart matrix. It removes Debian Python 3.11 but still contains FFmpeg/TIFF libraries, browser Node and the unclecode-litellm fork. The previous accepted crawler's 25 critical scanner rules were classified as 22 historical project-metadata locations and three installed OS components; that is not exploitability proof and is not a scan of the candidate.

Docker Scout metadata transmission was rejected by automatic approval review, and explicit user authorization remains unresolved. Obtain that authorization before that external scan; do not bypass the rejection. Other authorized local review can continue independently.

Acceptance:
- Bind a fresh advisory report to the exact candidate, map scanner findings to installed distributions/binaries/source, review forked code independently of package naming, and record remediation or reachability rationale. Retain historical findings without treating them as current runtime proof.
- Audit current exact app `be53…`, not historical releases. Audit tooling is now date/image-bound with dry-run and explicit metadata acknowledgement; no external scan occurred. Offline runtime manifests are delivered, but do not replace advisory/source review.
- Freeze or record complete dependency/browser/OS/build manifests and source provenance. Base pins alone do not make mutable apt repositories, broad Python ranges and browser downloads reproducible. Every newly built image must be retested.
- Resolve actionable high/critical findings or record a concrete risk/mitigation decision before rollout; a lower raw finding count is insufficient acceptance.
- Use fresh private baseline/backup, exact passing candidate and repaired helper. Verify original source hashes, settings and dependent services after release. Do not substitute plain official `latest` for the reviewed candidate.

### UP-04 — Recovery scope and companion updates

Delivered: quiesced 13-file recovery set with original environment, full forward DB/vault/content/config restore, authenticated local encryption roundtrip and wrong-key rejection, candidate/old Obsidian copied-state restart, and Archive old/candidate/old saved-state startup/restart. There are zero original saved provider keys; a synthetic nonempty key roundtrip passed. Off-host destination/key escrow and interactive companion checks remain. These are valuable bounded checks. They do not prove atomic full-stack backup, actual saved-key recovery, coordinated downgrade, or plugin/interactive compatibility. Scheduled DB/content/vault/Obsidian archives are sequential; the pre-upgrade helper pauses four background writers and saves baseline/SQL/vault. Desktop/archive/editor writes and private environment/crawler/proxy/archive state need explicit recovery scopes.

Acceptance:
- Define consistent restore sets and writer-quiescence protocol. Manifest DB/content/vault/Obsidian config, protected original key/environment, crawler launch/config, proxy storage/config and Archive Desk state as appropriate to each scope; record omitted state.
- Verify hashes/ownership and an off-host copy, then restore into empty isolated destinations. Test meaningful content, identity/preferences/connections/citations/PDF jobs and actual credential usability without revealing saved secrets.
- Exercise coordinated app/crawler rollback including configuration and key preservation. Older code on a newer schema is not accepted recovery without compatibility proof; prefer matched pre-upgrade restoration when necessary.
- Obsidian: acquire exact candidate, copy saved state, test startup/restart and representative read/edit/plugin flows. Test old runtime with changed config or prove restoration of the matched original set.
- Archive Desk: recover image/source/build provenance and saved-state backup before recreation. Test restored browser/app/state workflows and restart without accessing real provider accounts; demonstrate rollback. Empty-state startup alone is insufficient.

### UP-05 — Answer outcomes and evaluation

Phase A is deployed: distinct answered, insufficient-evidence, provider-error and publication-conflict states, zero-citation abstention and guarded retry UI pass isolated tests. Phase B ran 40 invented facts on exact installed qwen2.5:3b: supported-answer accuracy 1.0, abstention 0.0. A stricter few-shot experiment failed both metrics and outcome/citation validation. These profiles are not accepted. The conditional profile subsequently passes40 held-out invented cases with supported answers/abstention/validIDs1.0 at context8192/output1400; final image schema/prompt/model/config equivalence verified. Production AI remains paused. Wider corpus and multi-source quality are not certified; retrieval quality is a separate metric.

Acceptance, phase A (no real model needed):
- Persist and display distinct answered, insufficient-evidence and provider-error outcomes; support honest abstention with zero fabricated citations.
- Test no match, related evidence missing the requested fact, malformed output, excluded evidence, source revision changes and AI pause with synthetic providers. Preserve generated-evidence exclusion and exact citation snapshots.
- Keep retryable provider failures separate from valid abstention and distinguish them in question/review workflows. Test migration/repeated processing behavior.

Acceptance, phase B (explicit evaluation authorization):
- Freeze labelled answerable and deliberately unanswerable fixtures; record model/config/prompt/index versions and approved data scope. Set citation-support, factual accuracy and abstention thresholds before the run.
- Report retrieval recall separately from answer support/accuracy, abstention and latency; require zero scope/exclusion violations. Publish sanitized aggregate results and examples from approved fixtures only.
- Do not enable production AI or send personal notes as a side effect of tests. Semantic/hybrid retrieval is considered only if this evaluation shows a measurable lexical gap.

### UP-06 — Performance and operator acceptance

Stored search vectors, an independent bounded PDF loop and separate tokenized reindex notifications are deployed. Notifications avoid full-scan document-lock waits and preserve completion racing a scan; whole-scan atomicity stays intact. Frozen 10k SQL retrieval p95 is 1.406 seconds with recall 0.96 (prior 1.923 seconds; historical comparison, not controlled A/B). A real 1k full-scan/four-reader baseline measured p95 67.6 ms and pre-cycle PDF186ms; that earlier cycle still waited on arrivals during scans. The final independent-loop/notification test below replaces that scheduling behavior. Actual SQL plan and new narrow-screen/keyboard outcome/diagnostic inspection are recorded. Controlled10k concurrency now meets p95709ms target; during-scan PDF2476ms with racing completion indexed. Same-row warm SQL A/B p95515vs737ms supports the optimization.20 fresh PostgreSQL restarts measure cold-buffer p95595ms vs paired warm561ms; OS cache retained. Broader cold-host/resource and interactive companion recovery remain deployment-specific follow-up.

Acceptance:
- Measure SQL query plans, cold/warm p50/p95, concurrent search, scan throughput and PDF wait times on a frozen corpus; declare targets before optimization and compare identical cases.
- Reduce observed bottlenecks without lowering recall, permission filtering, citation integrity or durable interruption recovery. Recheck real SIGKILL/restart when scheduling changes.
- Verify signed-in stopped-crawler/provider-error/abstention/recovery UI, keyboard flows and narrow screens. Existing ten-screen review is scoped evidence, not complete accessibility certification.
- Keep resource monitoring and actionable errors visible without exposing private URLs, note text or credentials.

### UP-07 — Later server/device readiness

Delivered: isolated real device API pairing/idempotence/validation/revocation, Chrome/Safari source tests and a synthetic offline server Compose overlay. No server has been deployed; actual OS/CPU/hostname, off-host destination and native browser targets remain unspecified. The confirmed destination remains a permanent server receiving data from multiple devices. Before migration, verify HTTPS/gateway authentication, device pairing/revocation, durable offline delivery/idempotence, supported Chrome/Safari platforms and portable volume/key restoration. Define capability gaps from the current ingestion API rather than assuming old proposals are all still missing. Optional GPU parsing/MinerU, OCR, semantic search, object storage and external sync need separate resource/privacy decisions and evidence. They are not prerequisites for the completed local-library milestones.

## Delivery and continuation rules

1. Read [UPGRADE_CHECKLIST.md](UPGRADE_CHECKLIST.md), [AI_AGENT_HANDOFF.md](AI_AGENT_HANDOFF.md), applicable instructions and Git state. Recheck runtime; dated evidence is not live state.
2. Make the next bounded delivery with meaningful isolated failure/success tests. Default app harness is `python3 scripts/run_isolated_tests.py` (23 scripts); rerun for app changes, with companion-specific checks for companion-only changes.
3. Preserve the reference host vault, originals, review preferences, pause settings and unrelated changes. Keep fixtures disconnected from production and providers; keep backups/secrets private.
4. Save the fresh required backup, deploy the exact accepted image only when implementation is in scope, and verify source/settings/health. Never remove persistent volumes to solve deployment issues.
5. Append actual evidence/limits to WORKLOG.md and update a single checklist checkpoint. The user authorized upgrade implementation and Docker updates. This delivery does not imply automatic commit/push, production AI enablement or specifically blocked external metadata transmission. No elapsed wait substitutes for pending approval.
