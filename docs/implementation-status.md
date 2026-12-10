# Implemented capabilities and remaining work

First audited 2026-10-18 against application source, tracked tests, recorded 0.3.0
release evidence and the public deployed OpenAPI contract; rows updated through
release 0.4.0 (2026-12-10).
This is a feature inventory, not a new passing-test count or full readiness verdict.

**A read-only help assistant is implemented and ships switched off** (2026-12-09,
Phase 3 first release; see [assistant](assistant.md)). It answers from the public site
content and, for signed-in users, their own workspace/task state, on the local model.
It is enabled only after its held-out evaluation passes on the production model;
until then it is Unverified for answer quality and latency. Task agents and
workspace messages remain separate capabilities.

**Implemented** below means the named bounded capability exists in source and has
recorded release qualification, unless its narrower evidence is stated. **Partial**
means only the described subset exists. **Future** means not implemented in the
claimed scope. **Unverified** means required proof is absent. **Not selected** is
a deliberate current architecture choice, not a failed implementation.

## Feature-by-feature inventory

| No. | Capability | Current status and evidence boundary | Remaining work and build phase |
|---|---|---|---|
| 1 | Public multipage website | Implemented; [page renderer](../src/components/public-page.tsx), [content contracts](../tests/public-pages.test.ts) and recorded deployed export | Maintain actual feature/target wording; phases 1, 10 |
| 2 | Browser-local workspace | Implemented as a separate local interface; [workspace](../src/components/workspace.tsx); resets on reload | Do not treat its screens as saved backend features; phases 1, 3 |
| 3 | Persisted authenticated application | Implemented at `/control/`; [control UI](../src/components/control.tsx), [API](../backend/app/main.py) and recorded HTTPS flows | Remaining phase scope below stays open |
| 4 | Password login, session cookies and CSRF | Implemented for the bounded release; [identity routes](../backend/app/main.py), [HTTP tests](../backend/tests/test_platform.py) | Continued abuse/recovery qualification; phase 2 |
| 5 | Workspace invitations and role checks | Implemented with scoped membership/expiry/replay checks; [routes](../backend/app/main.py), [tests](../backend/tests/test_platform.py) | Broader tenant policy qualification; phase 2 |
| 6 | Session/member revocation and workspace stop | Implemented; [operations](../backend/app/operations.py), [regressions](../backend/tests/test_operations.py) | Full operational drills/telemetry; phases 2, 9 |
| 7 | Managed account enrollment | Implemented; public registration is closed for current operation; [operator account tests](../backend/tests/test_operator_account.py) | Email verification/public self-service qualification remains future; phase 2 |
| 8 | Admin MFA and self-service recovery | Opt-in TOTP two-step sign-in with single-use recovery codes, lockout, operator reset, operator password replacement and secret re-encryption deployed on 2026-12-05 after automated HTTP/operator tests (including PostgreSQL CI), a local browser flow and an end-to-end production HTTPS check; workspace owners are not yet required to enroll. Self-service password recovery remains future | Owner enrollment, then turning on the owner policy; step-up for sensitive actions; phase 2 |
| 9 | Database tenant RLS | Implemented in migration 0004: row policies on every workspace table for the restricted runtime role, a transaction-local tenant binding reset per pooled connection, explicit system scope for worker/operator paths; [RLS tests](../backend/tests/test_tenant_rls.py) run on PostgreSQL | Query-plan check on representative data; users/session tables stay account-scoped; phase 2 |
| 10 | PostgreSQL ledger and migrations | Implemented in scoped release; [database](../backend/app/database.py), [schema tests](../backend/tests/test_database.py), recorded restart/restore | Broader clean-host and version compatibility; phases 1, 9 |
| 11 | Workspace messages | Implemented; [message records](../backend/app/models.py) and [HTTP route/tests](../backend/tests/test_platform.py) | This is human workspace messaging, not a help chatbot; phase 3 |
| 12 | Rooms, threads, private conversations and mentions | Channels, private two-person conversations, one level of replies and in-app mentions implemented (migration 0007, tenant row policies, per-conversation limits, private conversations closed when a member leaves) with automated tests on SQLite and PostgreSQL and a fresh-context review; deployment is recorded in the changelog | Mentions with read state implemented (migration 0008); email or push notifications; per-message read state; private conversations are not separated by database policy inside a workspace, so new readers must filter by room; phase 3 |
| 13 | Tasks, criteria, statuses and revisions | Implemented; [task routes](../backend/app/main.py), [HTTP regressions](../backend/tests/test_platform.py) | Expanded collaboration journeys; phase 3 |
| 14 | Durable task execution | Implemented claims/leases/fencing, bounded retry/cancel and restart persistence; [brain](../backend/app/brain.py), [tests](../backend/tests/test_brain.py) | Expanded failure/ordering/compatibility qualification; phases 3, 9 |
| 15 | Live authorized SSE/replay | Implemented 2026-12-09: transactional outbox (row-level security), membership re-checked each poll with `revoked`, cursor replay via Last-Event-ID, `reset` on pruned cursors, heartbeats, max stream age, per-user/process limits; control page refreshes on change with polling fallback. Load testing of many concurrent streams is Phase 9 | Redis/pub-sub only if measured polling load requires it |
| 16 | Cited AI drafting | Implemented for selected sources and bounded tasks; [brain](../backend/app/brain.py), [provider](../backend/app/provider.py), recorded actual model/HTTPS workflow | Broader quality/latency holdouts and retrieval; phases 5, 7 |
| 17 | Separate AI Reviewer | Implemented as a separate context and evidence step; [worker logic](../backend/app/brain.py), [tests](../backend/tests/test_brain.py) | Does not prove a different model, independent organization or arbitrary-task quality; phase 5 |
| 18 | Protected isolated Python tests | Implemented for operator-approved Python profiles; [runner](../backend/app/runner.py), [cleanup tests](../backend/tests/test_runner_cleanup.py), recorded five real protected cases | Other languages/package builds/hostile customer workloads unqualified; phase 5 |
| 19 | Remote runner pairing and general runtime support | Future; current runner is host-local and narrowly bounded | Enrollment/revocation, short-lived grants, remote result identity and runtime qualification; phase 5 |
| 20 | Scoped repository access | Implemented operator-issued workspace/target/profile grants; [repository logic](../backend/app/repositories.py), [tests](../backend/tests/test_repository.py) | Broader remote connector grant lifecycle; phases 5, 6 |
| 21 | Artifact versions, hashes and downloads | Implemented for current text/code evidence; private workspace files with validation, quarantine staging, quotas, attachment-only downloads and backup coverage ([files](../backend/app/files.py), [tests](../backend/tests/test_files.py)) | Text extraction from uploads; virus scanning; streaming storage and archives beyond 10 MB files and 512 MB in total. Accepted risks: PDF screening is best-effort (hex-encoded streams are not decoded); text files may contain markup (never rendered); a signed-in account without a workspace can occupy an upload slot for up to 60 s; blobs from failed commits stay as unreferenced files; phase 4 |
| 22 | Distinct client and developer approvals | Implemented, bound to exact versions/hashes with stale rejection; [approval tests](../backend/tests/test_platform.py) | Full proposed expiry/audience/action policy matrix; phase 4 |
| 23 | Exact local Git publication and receipts | Implemented for dedicated operator-owned targets; [release logic](../backend/app/releases.py), [Git tests](../backend/tests/test_git_release.py), recorded exact approved bytes | General remote deployment is not included; phase 6 |
| 24 | Uncertain-action reconciliation and reports | Implemented for current delivery route; [delivery API](../backend/app/brain_api.py), [release tests](../backend/tests/test_releases.py) | New destinations need their own idempotency/recovery evidence; phase 6 |
| 25 | GitHub API/webhooks, rendered artifact host and customer deployment connectors | GitHub review-branch and pull-request delivery with signed, deduplicated webhooks implemented and tested (migration 0010); rendered artifact host and customer deployment connectors remain future | Separate-origin views and deployment targets in phase 6 |
| 26 | Text/Markdown sources and citations | Implemented selected immutable snapshots with hashes and revocation checks; [source routes](../backend/app/operations.py), [tests](../backend/tests/test_operations.py) | Search/ingestion lifecycle below remains future; phase 7 |
| 27 | Retrieval/RAG, indexed knowledge and persistent AI memory | Future beyond selected source context; owners can permanently erase a source, including its copies in run records, reapplied after restores ([API](api.md#source-erasure)) | Permission-aware ingestion/search, optional evaluated vectors, deletion/retention and holdouts; phase 7 |
| 28 | General chatbot/project-help AI assistant | Partial: read-only public help and signed-in guidance implemented and tested with a stand-in model; off in production until the held-out evaluation passes. Operator guidance is Future | Public help, signed-in guidance, operator assessment and ASSIST-01; phases 1–10 |
| 29 | Business workflow packs, schedules and skills | Schedules implemented: recurring drafts per IANA zone with DST, overlap, bounded catch-up and exactly-once rules ([API](api.md#schedules)); workflow packs and skills are Future | Accountability/content packs, DST/missed/overlap/retry rules and versioned skills; phase 8 |
| 30 | MCP/native agent integrations | Future; no qualified adapter claimed by this release | Scope/authentication/tool contracts and real-flow tests if selected; phase 8 |
| 31 | Frontend/backend deployment | Implemented; releases 0.3.0 and 0.4.0 deployed with recorded drift checks, migrations behind encrypted backups and source/live file parity ([release checks](release-checklist.md)) | Every later hosted change needs new drift/rollback/flow/parity evidence; phases 1, 9, 10 |
| 32 | AWS/GCP/Azure application surfaces | Future; [cloud status](cloud-costs.md) records no current app deployment | Native inventory, shared-hub placement, account/free-plan/cost and actual deployment evidence; phases 1–3, 9–10 |
| 33 | Health checks, logs and audit events | Implemented bounded subset; [health/API](../backend/app/main.py), [run events](../backend/app/brain.py) | Full correlated observability and alerts below are future; phase 9 |
| 34 | Correlated telemetry, dashboards and delivered alerts | Partial: a free external uptime check emails the owner on failure (active on the default branch; failure email confirmed with a deliberate-failure run on 2026-12-10); no aggregate metrics or dashboards | Metrics/traces/redaction/retention and triage; phase 9, OPS-07 |
| 35 | Encrypted off-host archive and isolated restore | Implemented: nightly encrypted archives with file content, off-host copy and isolated restore drills (latest 30 tables / 1,156 rows equal, files complete) | Not host-loss RTO or HA; phase 9 |
| 36 | Scheduled backup retention, clean-host recovery and handover | Partial: scheduled backups with retention and recurring drills run; clean-host recovery, achieved RPO/RTO and another operator remain Unverified | Freshness alerts, host-loss exercise and handover; phase 9, OPS-08 |
| 37 | Automated tests, CI and dependency/source checks | Implemented: 194 SQLite and 199 PostgreSQL backend cases, 30 frontend cases, contract snapshot, types/lint/build, dependency audits and source scans in CI on every push | Image/IaC reports, SBOM/signing remain Unverified; phases 1, 9 |
| 38 | Automatic edit enforcement and instruction loading | Partial: commit/CI checks pass in the release record; audit found fail-open/error and tool-matcher gaps. Larger Codex budget is configured, full fresh-session loading Unverified | GLOBAL-01/02 qualification before nontrivial code; phase 1, continuous |
| 39 | Customer-data legal/operational readiness | Partial: public policies and bounded security controls exist; legal/contractual/rights/retention/operational qualification is Deferred | Actual role/market/vendor/region assessment and necessary controls before onboarding; phases 2, 7, 9, 10 |
| 40 | 99% uptime and 1M+ simultaneous users | Unverified targets; [availability](reliability.md), [workload/scale](scalability.md) and [performance plan](performance-testing.md) specify future evidence | Operated 30-day coverage, staged load/burst/failure/recovery and approved capacity; phases 9–10 |

Kubernetes, microservices and Redis are **not selected** for 0.4.0. IaC alternatives
need explicit assessment; typed deployment templates are not a Terraform deployment.
Advanced capability exercises can be chosen for justified learning goals without
waiting for organic traffic, subject to isolation, cost authorization and real evidence.
Responsive/accessibility release checks cover selected journeys and widths, not a
full independent WCAG certification or every browser/screen-reader combination.

## Memory and engineering requirements

The feature inventory above concerns the application. Separate private development
records already exist: ignored project `memory/` with a valid link index, one
private dossier, a separate credential recovery file, preserved manual tooling and
an instructional study README. Current Claude memory routing points to this project.
These structural checks do not prove encrypted storage, effective loading in every
agent or complete credential lifecycle qualification. Private contents stay private.

| Memory/state layer | Actual status | Detailed requirement |
|---|---|---|
| Developer working memory — Rules 11/16 | Implemented private folder/index and project-local routing | Continuous ignore/index/routing verification; no app ingestion/publication |
| Master dossier and credential recovery — Rules 8/11 | Separate ignored files exist; recovery has unknowns and encryption/lifecycle qualification gaps | Dossier first; actual secrets stay outside prompts, public docs and product memory |
| Learning/manual evidence — Rules 13/21 | Ignored manual tooling preserved; study has README only | Extend only for requested learning; tracked automated tests stay separate |
| Persisted task/run/message/approval state | Implemented PostgreSQL workflow ledger | Not general AI memory or assistant conversation |
| Selected model/task context | Implemented bounded source snapshots, input hashes and separate review | Does not establish cross-run learning, persistent preferences or ongoing help chat |
| Assistant session context | Implemented in the browser: up to six turns, New conversation and Stop; nothing stored server-side | Bounded follow-up/correction, identity isolation, stop/reset and chat lifecycle |
| Long-term product/agent memory | Future, optional design choice | Owner/purpose/audience/provenance/version/expiry, controlled writes, correction/deletion and poisoned-memory tests |
| Retrieval indexes/embeddings | Future, optional technology choice | Derived authorized context, revocation/erasure/restore propagation, never an authority source |

See [memory requirements](../BUILD-PLAN.md#memory-layers-and-private-project-records)
and MEMORY-02/03. The expanded Rule 23 is also mapped to
[SD1–SD7](../BUILD-PLAN.md#rule-23-system-design-obligations) and
[DB1–DB12](../BUILD-PLAN.md#rule-23-database-engineering-obligations): explicit journeys,
invariants, diagrams, workload/latency/retry/consistency budgets, schema/migrations,
transactions/real-engine tests, query/pool performance, security, retention,
recovery and maintenance. Existing subsets do not close those broader gates.

## Assistant requirements, one by one

All rows describe the **general help assistant**, not the already implemented
task agents. Its [full contract and release gate](../BUILD-PLAN.md#project-specific-ai-assistant-requirement)
is ASSIST-01. Zahidul Islam owns this planned work; closure is required before that
assistant scope is enabled or advertised as implemented. No owner exception exists.

| No. | Assistant requirement | Actual status | Dependencies and future implementation |
|---|---|---|---|
| A1 | Visible chat/help entry point | Implemented, hidden while switched off: floating button on every page, AI disclosure, keyboard and Escape support | Accessible UI with AI identification; phases 1, 3 |
| A2 | Public feature/navigation/setup help | Implemented from public site content with cited pages; answer quality Unverified until evaluation | Maintained public knowledge, useful guided answers and links; phases 1, 5, 7 |
| A3 | Follow-up questions and corrections | Implemented: six-turn browser context, Stop and New conversation | Bounded conversation, stop/reset and unknown/stale/conflicting-answer behavior; phases 3, 5 |
| A4 | Signed-in account/task-state assistance | Implemented read-only: own workspaces and the open workspace's tasks/runs, membership and row-level security checked | Authorized live reads and identity/tenant rechecks; phases 2, 3, 7 |
| A5 | Staff/operator troubleshooting | Not implemented | Separate operator authorization, redacted diagnostics and runbooks; phases 2, 9 |
| A6 | Assistant action proposals/confirmations | Not implemented | Narrow tool schemas, exact preview/expiry/idempotency/result checks; existing task approval primitives are foundations; phases 4–6 |
| A7 | Human escalation and outage fallback | Implemented: contact link on every error, when the model marks an answer unknown, and for visitor questions with no matching page; button hidden when off or unreachable | Real published contact route and honest availability; core forms/navigation remain usable; phases 3, 9 |
| A8 | Chat privacy, retention and user controls | Partial: nothing stored server-side, local model only; legal review deferred | Session/persistent separation, lawful retention/deletion, provider/data assessment; phases 2, 7, 10 |
| A9 | Assistant quotas, disable/rollback and telemetry | Partial: switch, rate budget, concurrency cap and size bounds implemented; telemetry Future (Phase 9) | Central config, no paid fallback, bounded tools/context/usage and monitored outcomes; phases 5, 9 |
| A10 | Held-out assistant quality/security evaluation | Run on the development set with the production local model: score 0.25 against the 0.9 threshold, so the assistant stays off; a separate held-out set is frozen for the final check | Freeze thresholds, actual model/HTTP/UI cases, injection/privacy/permission/duplicate/outage tests and fresh review before release; phases 5, 10 |

## Verification and next work

Each row links the source and tests that establish it. Release 0.4.0 was verified with
the full backend suites on SQLite and PostgreSQL, the frontend suite, type checks,
lint, security scans, live HTTPS checks of the new features and source/live file
parity. Signed-in browser runs of the panels added after 2026-12-05 are not yet
recorded; their live checks ran through the API.

Next: owner two-step enforcement, customer-data legal review, telemetry and
dashboards, a host-loss recovery drill and staged capacity tests, then retrieval,
product memory and further connectors against their own criteria. No phase is
marked fully closed. See the [build plan](../BUILD-PLAN.md),
[phase summary](roadmap.md), [readiness limits](readiness.md) and dated
[release notes](https://github.com/Zahidulislam2222/synqharbor-ai/releases).
