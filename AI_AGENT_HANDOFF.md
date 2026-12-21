# AI agent handoff — Forgetful Me

Reviewed: **2026-10-11 10:37, Indian/Maldives (UTC+05:00)**.

Read [UPGRADE_CHECKLIST.md](UPGRADE_CHECKLIST.md) first, then [UPGRADE_PLAN.md](UPGRADE_PLAN.md) for remaining delivery acceptance. [PLAN.md](PLAN.md) owns confirmed purpose/architecture; [WORKLOG.md](WORKLOG.md) preserves chronological evidence. Do not recreate the old foundations from historical proposals.

## Next action

UP-01/02 are complete. The accepted crawler is running healthy with `unless-stopped`; rollout helper modern/stopped/config/idempotence and disposable rollback checks pass. App `forgetfulme-test:5ff05f4295f4` / `be53a8bcc9d1d` is deployed, source fingerprint `7cb22ede1d558bd0394e97181547fb4b6bca48cba430838fc26511a4a14ce309` (41 files). Source baseline is `20e42cc`, delivery uncommitted; preserve all current files. No automatic commit/push.

Next release gate is UP-03: specific Docker Scout candidate/current-app metadata transmission approval remains pending after another auto-review rejection. Do not invoke external scan merely because the CLI acknowledgement flag exists. Offline manifests/dry-run and candidate matrix against the new app are done; crawler3e099 remains undeployed. Finish runtime/fork/advisory and reproducibility decisions before rollout. For token/config changes use the helper's coordinated stopped-worker path and recreate the worker with the accepted app; never infer a new .env token updated an existing container environment.

## Current evidence and limits

Fresh pre-rollout core backup is `backups/upgrade-2026-10-11-102226/`, with protected original environment; original rows/settings, nonempty credential/notification roundtrip and restored runtime checks passed. Full frozen default harness passed 23 scripts against the exact deployed `be53…` image without rebuilding, including concurrent PDF completion followed by scanner SIGKILL and recovery. See [exact replay](reports/exact-release-tests-2026-10-11.json). The separate concurrent-library fixture passed. Final verifier passed five healthy exact-source/image app roles, 1,201 original sources, unchanged settings and 12 signed-in GETs; index 11,294 seen / 0 changed / 0 failed. Automation true / AI false; local indexing independently on.

Quiesced private recovery set `backups/recovery-20261010T085510587175Z/` passed checksums/permissions and full forward restore, with six restored authenticated pages. Actual provider keys=0; synthetic nonempty encrypted-key restore passed. AES-GCM bundle verified, but remains local; select off-host storage and separate key escrow. Recovered Archive rollback image563b324 is private filesystem state: never upload or scan it. Obsidian candidatea3324 and Archive candidate733584 passed copied-state old-runtime restart; they are not deployed and interactive/plugin/browser/provenance/security acceptance remains.

Structured question outcomes/retry and cached search vectors/independent PDF loop are deployed. Earlier baseline/few-shot model runs failed; conditional schema/profile passes40 held-out invented cases, answer/abstention/validIDs1.0 at8192context/1400output. Final app profile verified equivalent without repeated inference. Keep AI paused. This simple benchmark is not personal-corpus, multisource or end-to-end quality proof.

UP-06 now has10k four-reader/full-scan search p95709ms and during-scan PDF2476ms, race notification consumption proof, same-row warm SQL A/B515vs737ms and20 cold PostgreSQL-buffer cases (p95595ms vs561warm). OS cache retained; broad resource/cold-host and interactive recovery UI remain. Initial independent thread experiment still blocked on scan document updates; separate tokenized PDF notification rows fixed that without splitting the atomic scan. Require these race/latency regressions for future scheduling changes. UP-07 API/source/Compose readiness is tested; actual server hostname/OS/CPU, backup destination and native browser targets await user input. Xcode license/signing and server TLS/device tests remain.

## Files for the next deliveries

| Area | Entry points |
|---|---|
| Crawler operation and update | `compose.crawl4ai.yaml`, `infra/crawler/Dockerfile`, `scripts/deploy_crawler_candidate.py`, `scripts/modern_crawler_check.py` |
| Release/backup/audit | `scripts/run_isolated_tests.py`, `scripts/verify_release.py`, `scripts/backup_before_upgrade.py`, `scripts/backup.sh`, `scripts/container_audit.py` |
| Recovery | `scripts/recovery_snapshot.py`, `scripts/seal_recovery.py`, `scripts/full_restore_drill.py`, `scripts/desktop_restore_drill.py`, `scripts/archive_restore_check.py` |
| Answer outcome work | `app/wiki.py`, `app/wiki_routes.py`, `app/init_db.py`, `scripts/wiki_test.py`, `scripts/retrieval_benchmark_test.py` |
| Device/server | `scripts/device_readiness_test.py`, `scripts/addon_device_test.cjs`, `scripts/server_readiness.py`, `compose.server.yaml` |
| Search/scheduling | `app/library.py`, `app/library_index.py`, `app/library_worker.py`, `scripts/index_restart_test.py` |
| Evidence/publication safeguards | `app/evidence.py`, `app/publication.py`, `app/library_identity.py`, `scripts/publication_test.py` |

## Preserve and verify

Repository: `/Users/fa-001524/Documents/protos/forgetfulme`. Reference host vault: `/Users/fa-001524/Documents/llm-wiki/llm-wiki`; never rewrite/synchronize it automatically. Runtime stack vault is `/vault`. Keep fixtures on disposable private networks/volumes, without production defaults, live mounts, ports or real providers. Protect notes, reviewed drafts, preferences, evidence boundaries and independent duplicates.

Never print `.env`, saved keys, tokens, raw note contents, private URLs or provider responses in public artifacts. Private ignored backups use restrictive permissions. Do not remove persistent volumes, bypass the rejected external scan, or assume same-image/candidate-empty-state tests prove rollback. Use original key/environment and scoped matched sets for real recovery. Honcho is outside this upgrade scope.

## Delivery log format

Append a dated WORKLOG.md entry with request/scope, initial source/runtime state, changes/schema/index version, exact commands/results, tested/deployed image identities, source/settings preservation, backup/recovery scope, limitations and one concrete next action. Update the checklist's single checkpoint and acceptance boxes. For an app change run the frozen isolated harness, deploy the exact passing candidate when authorized and use verify_release against a fresh private baseline. For companion-only changes run the appropriate matrix/restore tests; do not claim the full app harness reran unless it did.
