# Resumable upgrade checklist

Checkpoint: **2026-10-11 10:37, Indian/Maldives (UTC+05:00)**. Committed baseline `20e42cc`; this delivery is uncommitted. The exact tested app has been deployed. UP-01, UP-02 and UP-05 are complete within recorded acceptance scope. UP-06 meets the declared concurrency/PDF targets and cold-PostgreSQL/UI scope; broader cold-host/recovery UI checks remain. UP-03/04/07 remain partial.

## Resume here

1. Read Git/instructions and recheck runtime; preserve all current changes. The crawler is now deliberately running on its accepted image with `unless-stopped`.
2. UP-03: obtain specific approval for sending exact candidate/current-app package and image metadata to Docker Scout. Automatic approval review rejected that transmission again. Do not bypass it. Then triage findings, finish crawler dependency/build reproducibility and decide the release.
3. UP-04: choose an off-host backup destination and separate key escrow. Complete representative interactive Obsidian/plugin and Archive Desk browser workflows before replacing either companion.
4. UP-05: the final conditional schema/profile passes40 held-out invented cases at context8192/output1400. Keep production AI paused; earlier baseline/few-shot failures remain evidence. Broader real-corpus/multisource quality is future evaluation, not implied by this gate.
5. UP-06/07: keep the measured10k/SQL/PDF race regressions; extend cold-host/resource and interactive recovery checks on the chosen deployment. Actual server OS/CPU/hostname and Chrome/Safari targets still need selection.

## Verified running release

- [x] Full frozen isolated harness passed **23 scripts** against the exact deployed `be53…` image without rebuilding, including repeated migrations, source/build/fixture guards and real 1k SIGKILL with a concurrent PDF completion. Disposable resources were removed. [Exact release replay](reports/exact-release-tests-2026-10-11.json). `concurrent_library_test.py` passed separately and is not counted in those 23.
- [x] Exact candidate `forgetfulme-test:5ff05f4295f4` deployed to web, worker, wiki-worker, library-worker and scheduler; all five healthy, **41 app files** matched.
- [x] Final `verify_release.py` passed **1,201 original source hashes**, unchanged controls and **12 authenticated GETs**. Latest observed index: **11,294 seen / 0 changed / 0 failed**. This is an observation, not a corpus-size benchmark.
- [x] Automation true / AI false; nullable ingestion controls unchanged. Local indexing remains independently enabled by default.
- [x] Crawler, DB, backup, Obsidian and Archive Desk healthy; proxy running. Honcho remains outside scope.
- [x] Private pre-deployment baseline: `backups/upgrade-2026-10-11-102226/`. New quiesced recovery set: `backups/recovery-20261010T085510587175Z/`; full offline forward restore passed. Fresh October11 core DB/vault/environment restore also passed, including nonempty notification/credential roundtrip and six authenticated pages. Encrypted local bundle also verified; no off-host transfer.

| Release role | Exact image identity |
|---|---|
| Deployed app | `sha256:be53a8bcc9d1d59c796cd1dae065a6b102066fa14260c6b6a8653b9d0b6ad924` |
| Running accepted crawler | `sha256:35eabc8e6da154873a6846bf95e6d11bb5bb1a97d129fa3d1efad21ba8bf81fe` |
| Tested crawler candidate, undeployed | `sha256:3e099e0a5b4ab2eb7c8e20d64be06d34ab626f4f36a2ec450f01e1d4bb1b7745` |
| DB/backup | `sha256:5fab158ded33436b060a9841ab8df3e69070e9db3ae07a92d12edd525f8f2988` |
| Proxy | `sha256:d13915e628d36145ba0df6728cfc6388f06e9981d91e0e36f6aab2b04aeba85e` |
| Running Obsidian | `sha256:0ae1b2ffe772a0b4b2107f24e3462d22fa6067706d5b2f8a7cde964f855db863` |
| Copied-state tested Obsidian candidate, undeployed | `sha256:a3324c3380f40a70d98058636a47db4afaca261907751a720afa4132c7f4c14e` |
| Running Archive Desk | `sha256:a2b034a967e2ff88b4c0308097f2c2c466f0086cba7954e4cd924939eb875a7e` |
| Recovered local Archive rollback image; private, never upload | `sha256:563b324c1e8b8fca0d9464deaad400676860f3b24159e56f7b5fd92fcc05921b` |
| Copied-state tested Archive candidate, undeployed | `sha256:73358403e0524062774cbb48891d91060913a07c213fa3fcb285eb87e83e9182` |

App fingerprint: `7cb22ede1d558bd0394e97181547fb4b6bca48cba430838fc26511a4a14ce309`. Snapshot environment/inspect files and encryption key stay in ignored owner-only storage. A local encrypted bundle/key on the same computer is not disaster recovery.

## Original milestones

- [x] FM-01–06: evidence boundaries, stable identity/citations/publication, resilient indexing, metadata/code fidelity, selected PDF extraction and ingestion controls; retain their recorded acceptance limits.
- [x] FM-07 within declared synthetic scope: retrieval, structured outcomes, exact held-out model profile and zero-invalid-ID gate pass. General personal/multisource prose quality is not certified.
- [x] FM-08: research/operator workflows and original scoped UI review; new outcome/diagnostic scoped review also delivered.
- [ ] FM-09: exact release, helper and expanded restore evidence delivered; security, reproducibility, off-host and interactive recovery gates remain.

## Remaining delivery checks

### UP-01 — Operation (P0, complete within observed scope)

- [x] Sanitized shutdown diagnostics reviewed; normal shutdown markers, no startup-failure markers. Original stop cause/intent remains unknown and is not inferred from exit 0. Lifecycle owner is standalone `crawl4ai`.
- [x] Accepted crawler resumed deliberately; worker DNS and health 200, unauthenticated metrics 401, bearer-authenticated metrics 200.
- [x] `unless-stopped` set; real stop/start across quiesced recovery and fixture lifecycle checks passed. App exposes available/unavailable/authentication-failed/stale diagnostics without credentials/URLs.

### UP-02 — Safe modern rollout (P0, complete)

- [x] Running/stopped modern preflight and stopped config copying pass; legacy launch recognized, unknown launch rejected without mutation.
- [x] Config/strong keys/restart policy, root environment and initial worker state preserved; same-image call is idempotent. Existing port/network bindings are retained by helper; fixtures intentionally publish no ports.
- [x] Real disposable success and running/stopped injected-failure rollback cases pass. Timestamped image-bound reports and private launch/config snapshots retained.
- [x] Completion marking corrected to follow successful report writing; three-case suite reran successfully. Legacy launch recognition is not a legacy runtime upgrade certification.

### UP-03 — Security and candidate release (P1, partial)

- [x] Exact crawler candidate matrix rerun against deployed app: extraction/restart, JWT expiration/auth gates, private/file/config destinations and active dependency checks pass.
- [x] Offline candidate/app runtime manifests include exact images, OS/Python packages, source hashes, browser revisions and browser Node `v24.21.0`.
- [x] Audit helper now has date/image-bound reports, dry run and explicit metadata-transmission acknowledgement. No new external scan performed.
- [ ] Specific Scout transmission approval, then fresh exact crawler/current-app scans and review.
- [ ] FFmpeg/TIFF, browser Node and unclecode-litellm source/advisory decisions and remediation.
- [ ] Full crawler transitive/hash/OS/browser build locking and reproducibility; current mutable apt/browser steps are not reproducible merely because the runtime was inventoried.
- [ ] Fresh baseline and reviewed exact crawler candidate rollout. Crawler candidate remains undeployed; functional tests do not clear security gates.

### UP-04 — Recovery and companions (P1, partial)

- [x] Quiesced matched DB/vault/content/desktop/archive/proxy/crawler state and original environment saved; checksum/owner-only checks, original running states restored.
- [x] New snapshot forward migrations, original rows/settings, restored FastAPI, content/config hash/ownership, nonempty synthetic state/key roundtrip pass. Actual saved provider keys: **0**, so original key decryption is not applicable, not claimed as a nonempty-key test.
- [x] AES-256-GCM local bundle: all 13 files roundtrip, wrong key rejected. Key separate in private local storage; no upload.
- [x] Obsidian candidate startup/restart and old runtime against the same candidate-mutated copied state pass; original vault source hashes preserved.
- [x] Archive running filesystem recovered into a private local rollback image. Copied saved state passes old/candidate/old startup/restart, app and noVNC HTTP checks; no providers or ports.
- [ ] Off-host copy plus separate key escrow and restore from that copy.
- [ ] Coordinated whole-release rollback/schema/config validation or tested matched pre-upgrade restoration; forward restore alone does not certify arbitrary older app code on new schema.
- [ ] Interactive Obsidian/plugin and Archive Desk browser/account/export workflows; reproducible Archive build/provenance and reviewed exact companion releases before recreation.

### UP-05 — Answer outcomes and quality (P1, scoped complete)

- [x] Answered/insufficient-evidence/provider-error/publication-conflict outcomes, additive migration and UI/provider-retry behavior deployed and tested; no evidence skips provider, abstention has no citations/note, invalid/unknown IDs rejected.
- [x] Signed-in HTTP labels, CSRF rejection, paused retry rejection, authorized synthetic retry and evidence/pause regressions pass.
- [x] Frozen 40 invented-fact local evaluation with declared thresholds and exact model digest; production AI untouched.
- [x] Failure investigation retained: baseline qwen2.5:3b answer accuracy 1.0, abstention 0.0; few-shot experiment answer 0.0, abstention 0.0 and invalid outcome/citation combinations. Neither is accepted. The baseline script checked ID validity less strictly than the subsequent experiment; do not call that baseline rate semantic citation support.
- [x] Conditional answered/abstention schema with ordered outcome, supported-ID enum and empty abstention citations passes40 held-out invented cases: answer/abstention/ID-validity1.0, errors0 at context8192/output1400. Final image schema/prompt/ordered properties/model/settings verified identical to the passing run. This is not general personal-corpus, end-to-end retrieval or multi-source semantic quality; production AI remains off.

### UP-06 — Performance and operator QA (P2, partial)

- [x] Stored search vectors/GIN indexes, an independent bounded PDF loop and durable revision-notification tokens deployed. The full scan transaction remains atomic; only a token observed by that scan can be consumed, preserving concurrent completion. 1k/10k frozen retrieval recall retained at 0.96; 10k p95 **1,406 ms** versus prior **1,923 ms** (historical comparison, not controlled A/B).
- [x] Real 1k full scan with four search clients: 40 queries, recall 1.0, p95 **67.6 ms**; pre-cycle PDF **186 ms**, during-scan arrival **1,430 ms**. Declared baseline targets met; sanitized actual SQL plan retained.
- [x] New diagnostic/outcome static fixtures rendered by accepted app functions/CSS, visually inspected at 390/1280 px; no page overflow; scope/project/preview/retry keyboard focus verified. Authenticated HTTP behavior tested separately.
- [x] Controlled10k four-reader/full-scan test meets targets: search p95708.8ms, before-cycle PDF244ms, during-scan PDF2,476ms (served during12.4s scan); racing completion visible after incremental indexing. Same warm SQL/ranked rows A/B: p95515ms cached vs737ms previous expression. Full23-script pause/cancellation/revision/SIGKILL regressions passed.
- [x]20 fresh disposable PostgreSQL restarts: cold-buffer p95595ms, paired warm p95561ms, recall1.0. OS cache retained deliberately; cold-host/resource tests remain deployment-specific follow-up.
- [ ] Full interactive recovery UI and broader keyboard/accessibility coverage; static snapshots do not establish companion usability.

### UP-07 — Server/device readiness (partial, destination dependent)

- [x] Isolated real pairing/batching/idempotence/URL-validation/revocation API test in the 23-script suite.
- [x] Chrome source queue/import test and Safari source private/excluded-load, restart/offline/partial-acknowledgement/re-pair tests pass; no real history used.
- [x] Server Compose overlay validates offline with synthetic hostname: only gateway 80/443 published, private DB/crawler networks and desktop auth routing retained. Not deployed.
- [ ] Actual server OS/CPU/hostname/firewall/DNS, issued HTTPS/auth route checks and target-volume restoration.
- [ ] Chosen native Chrome/Safari installation, pairing/offline/revoke tests and Safari conversion/build/signing; Xcode license remains a user action.

## Evidence and checkpoint protocol

Current reports: [rollout](reports/crawler-rollout-tests-2026-10-10.json), [preflight](reports/crawler-preflight-tests-2026-10-10.json), [crawler matrix](reports/new-base-crawler-check-2026-10-11.json), [runtime manifest](reports/crawler-runtime-manifest-2026-10-10.json), [desktop recovery](reports/desktop-cross-version-2026-10-10.json), [archive recovery](reports/archive-cross-version-2026-10-10.json), [encrypted bundle](reports/sealed-recovery-2026-10-10.json), [fresh core restore](reports/final-core-restore-2026-10-11.json), [answer baseline](reports/answer-quality-2026-10-10.json), [failed prompt experiment](reports/answer-quality-fewshot-2026-10-10.json), [passing held-out profile](reports/answer-quality-final-app-2026-10-11.json), [final profile equivalence](reports/answer-quality-profile-2026-10-11.json), [retrieval](reports/retrieval-upgrade-2026-10-10.json), [1k baseline](reports/concurrent-library-2026-10-10.json), [10k fixed scheduling](reports/concurrent-library-10k-fixed-2026-10-11.json), [cold PostgreSQL](reports/cold-library-2026-10-11.json), [new UI review](reports/upgrade-ui-review-2026-10-10.md), [server readiness](reports/server-readiness-2026-10-10.json).

Append actual checks/failures, source/image identities, preservation/settings, recovery scope and next action to WORKLOG after each bounded delivery. Update this single checkpoint. `[x]` requires evidence; build, edits, inventory and process startup are not substitutes for deployment, security review, model quality or interactive recovery.
