# SynqHarbor AI Production Build Plan

Planning date: 2026-10-16. Reconciled with the deployed release and updated global
rules on 2026-10-18. **Release 0.4.0 (2026-12-10) has a deployed frontend and backend.** Both
bounded drafting/review/approval/delivery and Python coding/protected-test/review/
approved-Git workflows have real HTTPS qualification evidence. All ten broader
phases remain open; a working subset does not close an entire phase.

**Re-audited 2026-12-05 against the current 26 global rules.** Rules 25 (six project
context documents) and 26 (owner actions front-loaded before execution) are now
mapped, every phase carries an entry checklist, and the
[audit findings](#global-rule-audit-of-2026-12-05) list what must close first. This
was a documentation and structure audit: no test, deployment, live-host check or
provider call was rerun, so all release evidence below keeps its 2026-10-18 date.

This document separates the current baseline from future implementation. Phase
workstream tables describe the intended full scope, including unfinished work;
the status blocks state what actually exists. See [core boundaries](docs/core-engine.md),
[release readiness](docs/readiness.md) and [architecture](docs/architecture.md).

**Chatbot status: not implemented.** There is no general help-assistant component
or API in the current release. Workspace messages and task-bound draft/code agents
are distinct features. The 2026-10-18 source/API audit lists every capability in
the [numbered implementation inventory](docs/implementation-status.md), including
ten missing assistant requirements. The owner explicitly selected audit/plan updates
only; the assistant contract below is future implementation, not delivered software.

Build a self-hosted collaboration platform for small software and automation agencies. The first complete workflow is a client change request, explicit acceptance criteria, an isolated Builder, protected tests, an independent Reviewer, a artifact view, separate client and developer approvals, and a recorded release receipt. Later business and content workflows reuse this foundation.

The cost policy is **USD $0 in new service charges**. Reuse the existing server and domain; these already have ownership costs and are not literally free infrastructure. Use free software and qualified no-cost cloud plans. Development labor, electricity, existing connectivity, and existing subscriptions are outside the incremental service-cost target. No new paid subscriptions, paid model APIs, cloud VMs, managed databases, trial-credit-dependent production, or paid fallback routes are required.

This is a build and release specification. It does not authorize provisioning, signup, publication, a server change, or spending during the planning task. Provider eligibility, live capacity, DNS, and credentials must be checked during execution. A blocked cloud deployment remains blocked; a local emulator cannot be counted as a real three-cloud deployment.

## Implemented baseline and phase status

**Evidence baseline:** [v0.4.0 release](https://github.com/Zahidulislam2222/synqharbor-ai/releases/tag/v0.4.0) is current: 194 backend cases on SQLite and 199 on PostgreSQL 18 with row-level
security, 30 frontend cases and live checks of each new feature (see
[readiness](docs/readiness.md)). The original
[v0.3.0 release](https://github.com/Zahidulislam2222/synqharbor-ai/releases/tag/v0.3.0)
and [its release CI](https://github.com/Zahidulislam2222/synqharbor-ai/actions/runs/39091849375)
recorded 87 backend cases on both SQLite and PostgreSQL,
21 frontend cases, nine browser checks across three widths, both real model
workflows, five protected Python cases and exact approved Git bytes. An encrypted
production archive restored with all 21 tables matching; the controlled repeat
drill took 17.27 seconds. This is not whole-host disaster recovery or an achieved
continuous RPO/RTO. The subsequent audit matched 181 frontend and 30 backend live
files plus service configuration. These are dated release/audit results, not tests
rerun by editing this plan, a broad model-quality benchmark or customer traffic.

| Phase | Implemented and supported by the baseline | Work remaining before full phase closure |
|---|---|---|
| 1 Foundation | Multipage website, authenticated control UI/API, typed settings, migrations, CI, versioned deployment and byte parity | Repair/verify automatic edit enforcement and instruction loading; complete threat/control evidence, supply-chain qualification and planned cloud gates |
| 2 Identity and tenancy | Argon2 passwords, opaque sessions, CSRF, invitations, membership/role checks, session/member revocation, restricted PostgreSQL role, TOTP two-step sign-in with an owner-enforcement setting, session list, row-level security on 22 tables | Owner enrollment then enforcement, self-service account recovery, RLS query-plan check, broader identity qualification and provider gates |
| 3 Collaboration and execution | Persisted workspace messages/tasks/events, criteria, durable worker claims/leases/fencing, bounded retries/cancellation and restart persistence | Full compatibility qualification; outside notifications. Live updates (outbox + authorized SSE, 2026-12-10), rooms/threads/private conversations and in-app mentions are implemented |
| 4 Artifacts and approvals | Immutable artifact hashes/revisions, authenticated evidence/downloads, separate client/developer decisions, stale-approval refusal and real receipts | Private uploads with type/content checks and quotas are implemented; remaining: broader audience/expiry/action-policy cases and isolated rendered artifact views |
| 5 AI and sandbox | Pinned local Ollama, separate Builder/Reviewer contexts, bounded correction, protected rootless gVisor Python cases and boundary/cleanup checks | Remote runner enrollment/short-lived grants, general runtime capability UI, held-out quality/latency/OOM qualification and broader languages |
| 6 Client delivery | Dedicated operator-granted Git scope, exact proposed file map/base, protected tests, distinct approvals, atomic publication and uncertain-outcome reconciliation | GitHub review-branch/pull-request connector with signed webhooks is implemented; remaining: independently isolated rendered artifact destination, customer deployment connectors and full destination recovery cases |
| 7 Knowledge and memory | Selected text/Markdown task snapshots, IDs/hashes/citations and source revocation checks; private developer memory exists separately | Product/assistant memory controls, ingestion/indexing/search, optional evaluated embeddings, ownership/provenance/expiry and correction (permanent source erasure replayed after restore is implemented) and held-out isolation/quality tests |
| 8 Business workflows | Shared drafting, review, approvals and durable execution primitives are reusable | Schedules with time zone/DST/overlap/catch-up handling are implemented; remaining: accountability/content workflow packs, versioned skills and qualified optional MCP |
| 9 Operations | Health checks, bounded logs/events, stop/revoke controls, encrypted off-host archive, isolated restore and restart evidence | Nightly encrypted backups, restore drills, graceful restarts and an uptime check with a confirmed failure email are implemented; remaining: correlated metrics/traces/dashboards, failure/load/soak tests, clean-host recreation, handover and ongoing RPO/RTO evidence |
| 10 Qualification and growth | Scoped operator-managed 0.4.0 release and public security/privacy/legal/scale/recovery documentation | Customer-data legal/contractual controls, broader independent audit, complete applicable acceptance suite, operated SLO, staged scale and any selected advanced capabilities |

**Status vocabulary:** Verified means the named check ran for its stated scope;
Failed means observed behavior misses a criterion; Unverified means required proof
is missing; Deferred means deliberately unfinished with owner, timing and consequence;
Not applicable means a documented scope decision. No phase is marked complete and
no completion percentage is inferred from test counts. The current bounded release
passed its own eight criteria; that is not global-rule or ten-phase completion.

### Next implementation order and ownership

Zahidul Islam is the accountable owner for all open items below; a future operator
must explicitly accept handover. Timing is tied to release/admission gates rather
than invented dates. Reassess at each phase and whenever data, providers or purposes change.

| Priority and phases | Deliverable and closure proof | Status, timing and consequence |
|---|---|---|
| Start — before 1 | Owner finishes O1–O5 in one sitting and each is verified (OWNER-01). Fresh drift snapshot, health check, advisory scan and encrypted backup replace the 2026-10-18 evidence. Pending documentation committed with the owner's go-ahead. Tracker and memory handoff current (CONTEXT-01). | Open since the 2026-12-05 audit; before any code or hosted change. Skipping it means building on unverified live state and stopping mid-phase for access. |
| P0 — 1, continuous | Edit hooks cover actual write tools on each supported OS; injected missing-tool/error/timeout cases block or clearly refuse an unverified edit. Verify complete instruction loading in fresh sessions. | Failed enforcement criteria / Unverified loading; before the next nontrivial implementation. Successful CI alone cannot close this gate. |
| P1 — 2, 9, 10 | MFA/recovery, tenant controls, legal/vendor/data map, telemetry with delivered/triaged alerts, scheduled encrypted backups with retention/freshness and repeated restores; full supply-chain records | Deferred/Unverified; before customer enrollment or unattended operation. Retain closed enrollment and operator supervision until qualified. |
| P2 — 3–7 | Finish project-assistant guidance, collaboration/push, artifact isolation, runner/connector contracts and permission-aware retrieval; each feature passes its own real-flow/failure tests | Deferred beyond bounded workflows; before enabling or advertising each feature. Existing local Git delivery does not imply remote deployment capability. |
| P3 — 8 | Accountability/content packs, schedule policy, skills and optional scoped integrations | Deferred; after their identity/authority/knowledge dependencies pass. No unattended messages or external publication. |
| P4 — 9–10 | Baseline workload, burst/reconnect/dependency failure, clean-host recovery, older-client compatibility, operated SLO and staged expansion | Deferred/Unverified; before raising admission, SLA or capacity commitments. Advanced learning exercises may proceed earlier in isolated, authorized environments. |

Documentation changes do not repair the P0 controls or implement any future feature.
Every proposed service/action must separately satisfy the money rule: state amount,
coverage and one-time/recurring nature and stop for fresh confirmation before an
action that could incur charges. Unknown pricing also requires stopping.

## Global-rule audit of 2026-12-05

Verdict: **the project does not yet follow every global rule.** Private-record
structure, ignore rules, separation of personal and automated tests, commit/CI
scanning and the scoped 0.3.0 release evidence hold. The rows below are the gaps.
"Fixed" means the structural change was made on the audit date; behavior that needs
a fresh session, a live host or an owner decision stays Unverified or Deferred.

| # | Rule | Finding on 2026-12-05 | Status and where it closes |
|---|---|---|---|
| A1 | 25 | No tracker existed: the repository has no issues and there was no task file. Requirements, architecture, design, memory and rules roles had owners; the tracker role did not. | Fixed: ignored root task file created and seeded from this plan. Keep it current each session; CONTEXT-01, Phase 1 and continuous |
| A2 | 25, 26 | This plan mapped 24 rules; Rules 25 and 26 were absent, so no phase required reading the context documents or front-loading owner actions. | Fixed in this update: rule map, gates G1/G9, phase entry checklists, CONTEXT-01 and OWNER-01 |
| A3 | 16 | The ignored agent-memory setting held a path valid for one operating system only. A native session on the other resolved it outside the project folder. | Setting corrected for the operating system in use; loading in a fresh session Unverified. Re-point and re-verify whenever the operating system changes; Phase 1 entry |
| A4 | 14 | Edit-time scanning is still not proven fail-closed: the machine scan log records secret-scanner timeouts on 2026-12-03 during other work, with no evidence that those edits were blocked. | Failed (GLOBAL-01 unchanged). Repair and prove missing-tool, error and timeout behavior before the next nontrivial code change; Phase 1 |
| A5 | 4, 9, 22, 23 | All drift, parity, health, backup, restore and dependency evidence is dated 2026-10-18. Nothing recorded since then shows a backup, drift check, advisory review or restore. | Unverified as of the audit date. Fresh drift snapshot, health, advisory scan and encrypted backup before any hosted change; Phase 1 entry, then scheduled in Phase 9 |
| A6 | 11, 25 | Seven tracked documents and one new status document carry uncommitted changes from 2026-10-18, so the published repository lags the local source of truth. | Open. Review, commit and push only with the owner's go-ahead; Phase 1 entry |
| A7 | 24 | No project assistant exists and no owner exception is recorded. Draft/code agents do not satisfy the rule. | Deferred, release-blocking for any "complete" claim. Contract frozen in Phase 1, first usable release in Phase 3, full verdict in Phase 10; ASSIST-01 |
| A8 | 22, 23 | Admin MFA, account recovery, tenant row policies, scheduled backups, alert delivery, telemetry and supply-chain reports (SBOM, image/IaC scans) are still missing. | Deferred/Unverified, unchanged since 2026-10-18; Phases 2 and 9 |
| A9 | 25 | The design document still describes workspace interactions as browser-tab-only, which predates the authenticated control interface. | Stale. Correct the wording and point to the tokens the control interface uses; Phase 1, owner agrees any visual change |
| A10 | 25 | This plan is over eleven hundred lines, and this audit added about 120 of them. It is too long to reread at every session start. | Accepted with a rule: sessions start from the project rules, memory handoff and tracker, then read only the phase section in work. Do not grow this file further; evidence goes to private records, and trimming it is a Phase 1 candidate for the owner to approve |
| A11 | 6 | The existing Google Doc still describes 0.2.0. Its protected local folder also holds one file that is neither tracked nor ignored. | Deferred to explicit Doc authorization; the owner decides whether that file is tracked or ignored. Phase 10 |
| A12 | 17 | All five global rule files contain Rules 25 and 26 with equal length; the three files on this operating system are byte-identical. This session loaded Rules 1–26. | Verified for this agent and operating system only. Loading in the other agents/environments Unverified (GLOBAL-02); Phase 1 |

Not rerun by this audit and therefore not re-verified: automated tests, type
checks, lint, builds, security scans, browser flows, live-host state, cloud
inventories, credential lifecycle and the configuration/hardcoding audit.

### Owner actions to finish before execution

Rule 26: work must not stop mid-phase for a login, signup, key or decision. Finish
this list in one sitting before Phase 1 starts. Each item is then checked with a
read-only call, a signed-in landing or a push dry-run and recorded privately. An
item the owner cannot finish is recorded Blocked and the plan routes around it.
**Nothing here approves spending:** any step that asks for payment details or could
create a charge still stops for the money warning and a fresh confirmation.

| # | Owner action or decision | First needed | Verification | If Blocked |
|---|---|---|---|---|
| O1 | Confirm deploy access to the existing host still works | 1 | Read-only connection and service status | No hosted change; local work continues |
| O2 | Confirm repository push access; decide whether the pending documentation is committed and pushed | 1 | Push dry-run | Work stays local and unpublished |
| O3 | Keep the signed-in browser connection available for interface and accessibility checks | 1 | Tab listing and one page read | Headless checks only; signed-in flows Unverified |
| O4 | Decide the assistant scope (public help, signed-in guidance, operator workflows) or record an explicit exception with a reason; name the knowledge owner | 1 | Decision recorded in the private dossier | ASSIST-01 stays open and blocks a "complete" claim |
| O5 | Decide whether the three-cloud milestone stays in scope; if yes, sign in to the existing AWS, GCP/Firebase and Azure accounts | 1 (Azure), 2 (AWS), 3 (GCP) | Native read-only inventory and plan readback per provider | Publish the static bundle on the existing host; milestone recorded Blocked |
| O6 | Authenticator app for admin MFA enrollment; hold the recovery codes | 2 | Enrollment and one recovery-code test on a test account | MFA stays Deferred; no customer enrollment |
| O7 | Provide a second human for the client/developer two-person flows, or confirm the owner plays both with separate accounts | 2 | Two distinct signed-in sessions | Two-human evidence labeled single-operator |
| O8 | Confirm the off-host backup destination, its online schedule and who holds the encryption key | 2 | Encrypted archive written and read back | Backups stay manual; unattended operation blocked |
| O9 | Confirm separate hardware for the runner, or accept host-local execution limited to reviewed fixtures; accept the chosen model's license terms | 5 | Runner heartbeat or recorded decision | Remote runner Deferred |
| O10 | Approve a disposable public test repository; create its scoped token or app and webhook secret | 6 | Read-only API call with the scoped credential | GitHub connector Deferred; local Git delivery only |
| O11 | Decide retention and deletion periods for messages, artifacts, chat and backups | 7 | Decision recorded | Lifecycle jobs not built; customer data blocked |
| O12 | Choose the alert delivery channel and any external uptime monitor; complete its signup | 9 | Test alert received and acknowledged | Alerts Unverified; unattended operation blocked |
| O13 | Approve the load-test window and limits on the shared host | 9 | Recorded approval with limits | Capacity stays Unverified; no admission increase |
| O14 | Name the legal review route and target markets before customer data; approve the pilot | 10 | Recorded decision | No customer data; pilot not started |
| O15 | Authorize the Google Doc update and re-consent to document access if the saved grant has expired | 10 | Readback of the same document ID | Doc and local PDF stay at 0.2.0 |

## Updated global-rule applicability and verification map

This is a public engineering mapping, not a copy of private machine rules or proof
of blanket compliance. Evidence with access details stays in ignored project records.
Open work inherits the owner/timing/consequences above and the phase exit gates below.

| Rule | Application and phases | Current status and next required evidence |
|---|---|---|
| 1 Research | Domain, users/data, execution risks, official sources before each change; all phases | Verified for bounded release research; reassess new features, jurisdictions and vendors before implementation |
| 2 Inventory | Native cloud inventories, scope/regions/pagination and billing cross-checks; 1, 9, 10 | Existing-host checks recorded; future provider inventory completeness Unverified before cloud actions |
| 3 Scope and authorization | Written requirements, environment, release type, alternatives and costs; all phases | Bounded operator-managed release authorized; future features, migration and charges require their own scope |
| 4 Evidence | Separate designed, implemented, executed, deployed and operated claims; all phases | Scoped release evidence Verified; continuous availability, customer readiness and scale Unverified |
| 5 Money | Explicit warning and fresh confirmation before chargeable actions; all phases | No new paid service in 0.3.0; a roadmap or growth target is not spending approval |
| 6 Existing documents | Assess/update the existing Doc only within scope; preserve URL and synchronize its PDF after an authorized update; 10 | Existing Doc assessed and stale; update Deferred to explicit Doc authorization; protected files unchanged |
| 7 Usage and handoff | Only actual provider meters; private checkpoint on requested switch; continuous | No meter inferred here; switching Not applicable to this update, recheck if requested |
| 8 Credentials | Ignored recovery values, restricted access, encrypted storage/backups and issuance/expiry/revocation procedures; 1, 2, 9 | Ignore/access checks recorded; full lifecycle, at-rest protection and revocation exercise Unverified across all dependencies |
| 9 Local-first releases | Snapshot/drift reconciliation, local checks, rollback, actual flows and source/artifact/live hashes; all deployments | 0.3.0 bounded release Verified; repeat for every hosted change; whole-host recovery remains open |
| 10 Candor | Explicit limits and actionable defects; continuous | Current plan distinguishes incomplete controls and future targets; review every public claim |
| 11 Dossier | Private canonical narrative first, preserve incidents, scrub public derivatives; continuous | Existing dossier/index maintained; update with every notable implementation/operation result |
| 12 Configuration | One typed environment boundary, validated maintained content, safe examples and secret/hardcoding audits; all phases | Release boundary/audit Verified for scoped changes; expand regression coverage for each new adapter/value |
| 13 Personal tests | Preserve ignored manual tooling and tracked automated suites; continuous | Existing separation Verified; no cleanup may delete personal checks |
| 14 Enforcement and supply chain | Active edit/commit/CI scans, verified sources/locks/images/IaC/licenses/SBOM/provenance; 1, 5, 9, 10 | Commit/CI scans Verified; edit enforcement Failed; dedicated image/IaC reports, SBOM and signing Unverified |
| 15 Acceptance | Criteria before code, real/failure/recovery flows, fresh-context review and explicit requirement verdicts; all phases | 0.3.0 scoped review/checks Verified; broader phase exits open; never count a missing gate as passed |
| 16 Private memory | Ignored project-local index and supporting evidence; continuous | Placement/ignore checks Verified. Agent-memory routing was wrong for one operating system (audit A3); setting corrected 2026-12-05, fresh-session loading Unverified |
| 17 Shared instructions | Keep all five existing global files synchronized and verify actual loading; continuous | Five stored files contain Rules 1–26 (audit A12); loading Verified for one agent/operating system, Unverified for the others. This update changes no shared rule file. |
| 18 Browser | Discover/test existing Chrome connection, preserve user tabs and private artifacts; UI phases | Isolated Chromium release checks Verified; current signed-in Chrome connection must be tested when needed, not inferred from headless results |
| 19 Other-project/career boundaries | Locate other projects before deeper work; career claims require their own live evidence | Other-project/career work Not applicable; this plan makes no professional large-scale operating claim |
| 20 Shared hubs | Verified existing hubs, app-prefixed names/tags, actual scope/isolation and no automatic migration; 1, 9, 10 | Future cloud placement Deferred; no app cloud deployment or account inventory asserted by this plan |
| 21 Study | Ignored instructional README initially; requested learning grounded in source/tests | Existing study orientation Verified; no bulk curriculum or publication implied |
| 22 Cost, security and law | Low-cost placement, applicable OWASP controls and US/EU jurisdiction/data/vendor assessment; all phases | Bounded synthetic-data scope; customer-data legal/contractual/MFA/rights controls Deferred before onboarding; no certification |
| 23 System design, database and operations | Seven system-design and twelve database-engineering obligations detailed below, plus infrastructure/operations; all phases | Implemented bounded subsets have source/release evidence; design budgets, broader database performance/security/maintenance and operated qualification remain Deferred/Unverified |
| 24 Project assistant | Public help, signed-in task guidance and separate operator workflows with maintained sources, server-authorized tools, conversation/privacy/cost limits and held-out evaluations; 1–10 | Draft/code agent foundations exist; broader assistant experience and full ASSIST-01 qualification Deferred. A chat widget alone does not close this requirement; exceptions require explicit owner agreement and a recorded reason. |
| 25 Context documents | Six roles, one owner each: requirements and architecture in the private dossier, design in tokens plus the design document, memory in the private folder, rules in the project instruction files, tracker in the task file. Read before nontrivial work and verify against source; update tracker, memory and changed documents in the same session; all phases | Five roles existed; tracker created 2026-12-05 (audit A1). Design wording stale (A9). CONTEXT-01 open until documents are current and a fresh session starts from them |
| 26 Owner actions first | Inventory every login, signup, key, consent and decision only the owner can make; ask once, verify each item, record access privately and route around Blocked items before a phase starts; all phases | Inventory O1–O15 written 2026-12-05; none verified yet. OWNER-01 open; Phase 1 does not start until its items are verified or recorded Blocked |

### Memory layers and private project records

Rules 11/16 concern the development agent's private project records. Rules 23/24
also concern application state, assistant conversation and optional long-term AI
memory. **These are different stores and requirements.** An ignored folder does
not implement product memory; persisted task history does not implement a chatbot.

| Layer | Current state and evidence boundary | Future requirement, phase and closure |
|---|---|---|
| Developer working memory — Rule 16 | Verified file/routing boundary: project-root `memory/` and `memory/MEMORY.md` exist and are Git-ignored; current index links resolve; ignored Claude configuration points to this project's memory | Continuous phase-1 gate: keep the index as links, notes project-local, verify ignore/tracked/reachable-history and supported routing before writes; requested provider-switch checkpoint stays here |
| Master narrative — Rule 11 | Verified private dossier exists/ignored; architecture, changes, evidence and append-only incidents are maintained | Update the canonical dossier first, then scrub authorized public derivatives; do not create competing master narratives; continuous |
| Credential recovery — Rule 8 | Verified ignored recovery file and required header/table structure; no values published. This is a secret store, not assistant knowledge | Complete unknowns, encryption/access/lifecycle/revocation qualification before applicable operations; phases 1, 2, 9. Never ingest it into prompts, RAG, app memory or public docs. |
| Learning material — Rule 21 | Verified ignored `study/` contains its instructional README | Add source-grounded teaching/interview material only when requested; no automatic curriculum, publication or protected-document update |
| Durable application records — Rule 23 | Implemented PostgreSQL messages, tasks, attempts, events, artifacts, approvals and delivery receipts; recorded restart/restore evidence | Schema/retention/query/recovery qualification below; phases 2–9. Records are authoritative workflow state, not automatically reusable agent knowledge. |
| Selected task/model context | Implemented bounded task/source snapshots and separate Builder/Reviewer contexts; stored run inputs/citations bind to source IDs/hashes | Preserve current grants/revisions at checkpoints. Task context does not prove ongoing conversation memory or cross-run learning; phases 3, 5, 7 |
| Help-assistant session context — Rule 24 | Not implemented: the general assistant itself is absent | Bounded follow-ups/corrections, identity/workspace isolation, explicit stop/reset and documented chat retention; phases 3, 5, 7; ASSIST-01/MEMORY-02/03 |
| Long-term product/agent memory | Not implemented; `MemoryItem` in the target model below is planned, not a deployed table/service | Permission-aware opt-in memories with inspection/correction/removal and provenance; phase 7. Select the simplest suitable store; vectors, graph databases and Redis are not mandatory. |

Private roots checked in this audit are ignored, absent from tracked files and
absent from reachable local Git history; this does not establish encrypted disks,
unseen remote history, all backup copies or every provider's effective instruction
loading. Private records are intentionally unavailable in the public repository.
No personal paths, credential values or private memory contents belong in this plan.

For future product memory, define purpose, user/workspace owner, audience, category,
source/version/hash, author/approval, creation/expiry and correction/deletion state.
Separate explicit user preferences, authorized facts, task evidence and untrusted
retrieved content. Model output, an uploaded instruction, failed/rejected work or
a prior memory must never grant tools, override policy or silently become trusted
instructions. Do not silently store sensitive data or merge users' histories.

Define bounded read/write/context quotas, retention, user-visible controls and
review/consent before promotion; contradictory, stale or unsupported memory must be
qualified or referred to the user. Authorization precedes retrieval and publication
and applies to derived snippets, embeddings, caches and citations. Revocation,
correction and erasure propagate to active derivatives; restored systems reapply
restrictions/tombstones before access. Document lawful immutable-backup retention
instead of promising immediate selective backup erasure. Keep source ownership and
memory schema/prompt versions, evaluate quality/poisoning and support rollback/disable.

Zahidul Islam owns these controls. Private-record hygiene is continuous; product
memory and assistant conversation remain disabled/unavailable until the relevant
phase-7 identity, lifecycle and actual HTTP/UI/adversarial tests pass. Existing
private `memory/` is not evidence for MEMORY-02/03 product behavior.
Persistent product memory is an optional design choice: record why selected or
omitted and test applicable controls. Bounded assistant session context remains a
separate Rule 24 requirement; omitting a vector database does not waive it.

### Rule 23 system-design obligations

The following rows expand the seven system-design bullets, rather than treating
the rule's title as a passed check. SD1–SD7 are requirement references, not extra
test passes. Zahidul Islam owns open work before the related feature/release or
admission expansion; missing evidence prevents the corresponding claim/promotion.

| Ref | Requirement and current evidence | Remaining verification and phases |
|---|---|---|
| SD1 | Critical journeys, invariants and prioritized requirements: bounded draft/code/approval journeys exist in [core workflows](docs/core-engine.md) and the acceptance registry | Complete per-slice functional/quality priorities, constraints and applicability before implementation; phases 1–10; DESIGN-01 |
| SD2 | Boundaries, state/identity/network/failure domains and objectives: [architecture](docs/architecture.md), diagrams and [SLO policy](docs/reliability.md) exist | Review context/component/deployment and normal/failure flow diagrams against each actual release; validate SLI/error/latency/RPO/RTO/budget/owner response. Operated objectives Unverified; phases 1, 9–10 |
| SD3 | Normal/peak/burst demand: [scale assumptions](docs/scalability.md) separate sessions, active users, RPS and AI jobs | Measure request mix/payloads, p95/p99, growth/retention, bandwidth, compute/storage/connections, quotas/cost, headroom and bottlenecks; compare estimates with reproducible workloads. Deferred; phases 1, 9–10; SCALE-01 |
| SD4 | Truth/ownership/consistency: PostgreSQL owns current workflow state; revision/lease/approval/release-intent guards and exact Git receipts are implemented | Document each transaction and acceptable staleness, partition behavior, synchronous/asynchronous contracts, event ordering/delivery, idempotency and compatibility. Exercise crash/uncertain-outcome reconciliation for every new dependency. Partial; phases 2–8; DATABASE-01/COMPAT-01 |
| SD5 | End-to-end budgets: typed inference/runner/Git limits, bounded attempts/correction and queue admission exist | Allocate user deadline across queue/provider/review/test/publication; prove lease/timeout compatibility, cancellation propagation and total retry/fan-out bounds. Assess circuit breaking, bulkheads, load shedding/backpressure/degradation, or record why inapplicable. Slowness/overload/recovery matrix Deferred; phases 3, 5–6, 9 |
| SD6 | Decisions/triggers: modular monolith, PostgreSQL ledger, local-only inference and bounded Python execution are selected | Record build/buy/reuse alternatives, consequences and review triggers; link material requirements to component/control/check/evidence/owner. Caches/replicas/sharding/services/regions need measured triggers or explicit capability goals, not user-count assumptions. Partial; phases 1, 9–10 |
| SD7 | Learning/capability goals: low organic traffic is not a blocker; Kubernetes/microservices/Redis are independent choices | Select justified exercises in isolated authorized scope, assess overhead/cost/maintained alternatives and execute the claimed capability. Current advanced-tool execution Not applicable to 0.3.0; reassess when selected; phases 9–10 |

Sources of truth must be explicit: database records govern current permissions and
workflow decisions; the dedicated repository's actual ref/bytes govern external Git
outcome; an intent or UI message alone does not prove publication. The public static
shell, future search indexes/caches, model responses and private developer notes
are not substitutes for either authority. Private APIs fail closed during database
unavailability; public static documentation may remain usable. Queue acceptance,
running inference and completed external effects are separate states.

The current worker performs model calls outside database transactions and rechecks
authority before publication. The full queue-to-model-to-review-to-Git latency
budget, database lock/query limits and multi-layer failure matrix remain Unverified.
Define propagation/cleanup behavior before increasing retries or adding adapters;
one layer's timeout must not permit another layer to continue an unbounded action.

### Deployment and critical-flow design views

This view records the current high-level deployment boundary; it is not a new
infrastructure execution or a host-failure resilience claim.

```mermaid
flowchart TB
    Browser[Browser: static UI and authenticated control] --> Gateway[Existing HTTPS gateway]
    subgraph Host[Existing shared host: one failure domain]
        Gateway --> Static[Static frontend]
        Gateway --> API[API identity: request authorization]
        API --> Ledger[(Private PostgreSQL: workflow state and text artifacts)]
        Worker[Separate worker identity] --> Ledger
        Worker --> LocalModel[Private pinned local inference]
        Worker --> Guest[Fresh rootless gVisor guest: protected Python cases]
        Worker --> Git[Dedicated granted Git target]
    end
    Operator[Authorized operator] --> Archive[Encrypted archive on existing off-host storage]
    Ledger -. Manual consistent backup .-> Archive
    Archive -. Controlled isolated restore drill .-> Restore[Isolated recovery database]
```

This sequence models the bounded delivery contract. Recorded evidence establishes
selected normal/stale/uncertain cases; broader partition/timeout/compatibility
qualification remains governed by SD4/SD5, DATABASE-01 and COMPAT-01.

```mermaid
sequenceDiagram
    actor Human
    participant API
    participant DB as PostgreSQL
    participant Worker
    participant Model as Local model and protected tests
    participant Git as Granted repository
    Human->>API: Submit authorized task and criteria
    API->>DB: Commit bounded run and revision
    Worker->>DB: Claim lease and fencing identity
    Worker->>Model: Build/test/review outside DB transaction
    Worker->>DB: Recheck grants/revisions; record immutable evidence
    Human->>API: Distinct client/developer exact-version decisions
    API->>DB: Validate authority; commit delivery intent
    Worker->>Git: Compare expected base and publish approved bytes
    alt Exact outcome verified
        Worker->>DB: Record verified receipt
    else Rejected before publication
        Worker->>DB: Record refusal without blind retry
    else Accepted outcome cannot be confirmed
        Worker->>DB: Retain uncertain state and reservation
        Human->>API: Request read-only reconciliation
        API->>Git: Inspect existing outcome
        API->>DB: Resolve from verified state
    end
```

### Rule 23 database-engineering obligations

These twelve rows map the twelve new database bullets to this project's actual
relational ledger. DB1–DB12 are requirements, not claims that all checks passed.
Current source references: [models](backend/app/models.py),
[database/migrations](backend/app/database.py), [coordination](backend/app/coordination.py),
[brain](backend/app/brain.py), [settings](backend/app/settings.py),
[schema tests](backend/tests/test_database.py), [HTTP tests](backend/tests/test_platform.py)
and [dedicated PostgreSQL parity fixture](backend/tests/conftest.py).

| Ref | Current implementation/evidence boundary | Required work, phase and release gate |
|---|---|---|
| DB1 Storage selection | PostgreSQL relational authority matches membership/approval/run/receipt transactions; SQLite is a development/test option, not PostgreSQL proof | Record access patterns, sensitivity, correctness/consistency, scale/cost/operations alternatives; retain actual engine/driver/digest and guarantees. Document why document/key-value/vector stores are optional derived choices. Partial; phase 1, before new storage selection |
| DB2 Schema and invariants | UUID/string IDs, integer epoch timestamps, foreign keys, task revisioning and selected uniqueness constraints exist; artifact/source content is database text | Document relationships, field types/precision/timezone/nullability, uniqueness, update/delete rules and ownership; justify denormalization/partition keys and test invalid/duplicate/boundary records. Full model/invariant matrix Deferred; phases 2–4, 7 |
| DB3 Migrations | Frozen versioned additive Alembic revisions, verified legacy adoption, drift checks and migration lock exist; destructive downgrade is refused | Clean setup and upgrades from every supported release with representative data; measure locks/rewrites, staged expand/contract and bounded/resumable backfills; inject partial failure and test rollback/forward recovery with required recovery point. Broader matrix Deferred; phases 1, 6, 9 |
| DB4 Transactions and concurrency | Commit/rollback framing, optimistic task revisions, workspace/row locks, unique request keys, worker fencing and uncertain-publication handling exist | Specify actual isolation/consistency per critical flow; test rollback, lost updates, duplicate/concurrent writes, relevant deadlocks/serialization failures and bounded whole-transaction retry. Do not infer behavior from a default isolation label. Partial; phases 3–6, 9 |
| DB5 Access security | ORM value binding, hidden parameters, restricted runtime role and separate migration identity exist; runtime owner/superuser/BYPASSRLS checks have recorded evidence | Review dynamic identifiers/operators and allowlists, network/admin endpoints, authentication, certificate-verified network TLS and at-rest/key protection. Tenant RLS is implemented (migration 0004, 2026-12-09); test denials under actual runtime identity. Transport/encryption qualification Unverified where not evidenced; phases 2, 9 |
| DB6 Environment separation | Dedicated named test database guard and separate runtime/migration URLs exist; current qualification uses controlled data | Verify dev/test/staging/production account/database/export/replica/support separation and approved anonymization; no sensitive production data/secrets in lower environments. Complete inventory/access proof before customer data; phases 1–2, 9 |
| DB7 Query performance and pools | Selected indexes, bounded lists and typed pool size/overflow/wait settings exist; health connection-ownership regression exists | Representative volume/skew EXPLAIN/query counts/N+1, stable pagination, slow-query/lock/transaction deadlines, aggregate multi-process pool budget and exhaustion tests. Assess actual driver pooling/session/prepared-statement behavior. Deferred beyond bounded regressions; phases 3, 7, 9 |
| DB8 DB-to-external effects | Durable runs/events and delivery/release intents support bounded Git reconciliation; separate worker executes effects | Document the selected intent/outbox consistency strategy and crash windows, commit uncertainty, ordering, duplicates and replay for each new connector. No exactly-once claim from commit/ack alone. Partial; phases 3, 6, 8 |
| DB9 Data lifecycle | Source revocation blocks future dependent publication; automatic complete retention/erasure is not implemented | Define archival/delete policy through replicas/caches/exports/search/vector/assistant memory, with restricted lawful backup retention; reapply tombstones/grants before restored access. Deferred; phases 7, 9–10; MEMORY-03/LEGAL-01 |
| DB10 Backup, PITR and replicas | Encrypted manual production archive, isolated 21-table equality and application restart/readback are recorded; no PITR/replication/host-failover claim | Select frequency/PITR from RPO; include roles/grants/extensions/configuration/key dependencies. Test restored application, recovery point and achieved RPO/RTO; if replicas selected, test lag/stale reads/failover/reconnect and conflicting-writer prevention. Deferred beyond manual drill; phase 9; OPS-08 |
| DB11 Maintenance and monitoring | Health and bounded service logs exist; full database operations are not qualified | Plan supported engine/driver upgrades, statistics/vacuum or engine-specific cleanup/compaction/index care; own slow-query/lock/deadlock/pool/storage/replication/backup alerts. Test storage/quota exhaustion/recovery in isolated authorized environments. Deferred; phases 9–10 |
| DB12 Real-engine qualification | Recorded SQLite and dedicated PostgreSQL suite results plus actual role/restore checks exist | Re-run critical schema/query/permission/migration/concurrency/recovery cases on the supported actual engine/version. Retain differences and untested managed-service behavior as blockers; mocks/SQLite alone cannot close this row. Scoped evidence Verified, expanded qualification Deferred; continuous, DATABASE-01 |

Zahidul Islam owns open DB rows. Close security/environment/lifecycle requirements
before customer data, migrations/compatibility before related releases and workload/
recovery/maintenance requirements before admission expansion or unattended operation.
Unselected PITR/replicas/shards are not automatically required infrastructure, but
the RPO/consistency decision and consequence must be recorded. No database query,
write-producing EXPLAIN, load test, migration, failover or provisioning is executed
by this planning update; use isolated data and authorization/cost gates when testing.

Official references reviewed 2026-10-18: [PostgreSQL constraints](https://www.postgresql.org/docs/current/ddl-constraints.html),
[isolation](https://www.postgresql.org/docs/current/transaction-iso.html),
[EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html),
[PITR](https://www.postgresql.org/docs/current/continuous-archiving.html) and
[SQLAlchemy 2.1 sessions](https://docs.sqlalchemy.org/en/21/orm/session_basics.html).
Documentation URLs are research sources, not evidence of the deployed engine
version, service guarantees, configured isolation or a completed database test.

### Cross-cutting execution obligations for the other rules

The 26-rule map above is an applicability index. These operational obligations,
the memory/design/database detail and the phase gates supply the actual checks;
a mention, a policy file or a green scanner is not an execution pass.

| Rules | Required execution evidence or preserved boundary | Current limit, owner and timing |
|---|---|---|
| 1, 3, 4, 10, 15 | Before each nontrivial slice: domain/jurisdiction/data research, prioritized journeys/invariants, acceptance/failing case, alternatives and scope. Report designed/implemented/executed/deployed/reviewed/operated separately and retain criterion-level verdicts. | Release evidence is bounded; full phase requirements open. Zahidul Islam, before implementation/promotion and after material changes. |
| 2, 20 | Native cloud inventory with actual scope/regions/permissions/pagination/completeness, billing cross-check, verified shared-hub eligibility, app-prefixed names/tags and centrally owned targets | Future cloud milestone Deferred. Do not guess resource lists or infer isolation/permission from a label/display name. Before any allocation/migration; preserve unrelated workloads. |
| 5, 7, 22 | Stop with the exact money warning before any possibly chargeable action; state unknown price as unknown. Distinguish credits/trials/allowances, retained scale-down costs and alerts from hard caps. Use actual provider meters only; checkpoints/switching only when requested. | No new charges authorized here; no fake usage percentages. Before signup/payment info, paid API/test/integration, billing/upgrade/autoscaling or teardown with cost. |
| 6 | Edit an existing authorized native Doc ID, preserve its URL; prepare/read back content, export the same ID to a valid nonempty PDF before replacing the canonical copy, preserve last good PDF on failure and report result | Existing Doc assessed; update/locked local files remain Deferred to explicit Doc authorization. Local repository documentation does not unlock them. |
| 8, 12 | Recover actual credentials privately, mark unknowns, protect access/encryption and issuance/expiry/revocation history. One typed settings boundary and validated content; audit env/examples, hardcoding/duplicates, source/staging/history and built outputs | Ignore/header/table checks exist; full recovery completeness/encryption/revocation Unverified. Never print values, use secret command arguments or ingest private records into AI. Before credential/config changes; repeat full gates after refactors. |
| 9 | Snapshot touched live files before editing, reconcile live-ahead drift locally, reproducible build/source manifest, compatible migration/backup/rollback, actual authorized journeys and every-file/artifact parity | 0.3.0 has scoped records; each later deployment needs fresh evidence. This documentation audit performs no hosted change. |
| 11, 13, 16, 21 | Private dossier first, preserved incident lessons, project-local memory/index/routing and separate secret store; preserve ignored manual tooling and tracked automated suites; instructional study README initially | Structural/ignore/routing checks Verified in this audit; no personal tests deleted, curriculum generated or private narrative published. Continuous. |
| 14 | Active edit, commit and CI scanning, including missing/broken/error/timeout behavior; registry/source/support/lock/digest/license review, package/container/IaC reports, SBOM/provenance/signing by risk; least-privilege build/deploy credentials | Commit/CI evidence does not close edit-enforcement or missing supply-chain reports. No disabling/exclusions/suppression to pass. GLOBAL-01/SUPPLY-01 before applicable promotion. |
| 15 | Real HTTP/CLI/UI normal/denied/concurrent/failure/recovery cases, exact source fresh-context review, explicit Failed/Unverified/Deferred/Not applicable outcomes; deferred owner/timing/consequence and escaped-defect log | Earlier review applies to its recorded source/scope. Prose edits do not recertify code; unavailable gates must be named. Before implementation releases. |
| 17, 18 | Five existing rule files remain nonempty/synchronized with section uniqueness, but verify actual agent loading separately. Discover/test the current supported Chrome connection, preserve user tabs and store artifacts privately. | Current five files match including expanded Rule 23. Larger Codex loading budget exists, effective fresh-session loading Unverified; latest Chrome connection failed. No broad browser-unavailable claim. |
| 19 | Before deeper work on another project, use its private location registry and owning evidence; career facts/rates follow their live owner policy | Not applicable to this project's documentation audit. No other-project edits, applications or career/large-scale operating claims authorized. |
| 22, 24 | Assess actual OWASP/domain threats, TLS/auth/tenant/session/recovery/MFA, validation/data access/upload/abuse and supply chain; identify markets/roles/sensitivity/vendors/regions/agreements/transfers/rights/retention/breach obligations. AI adds permitted tools, untrusted sources, transparency, evaluation and cost controls. | Customer-data and assistant qualification Deferred; current documentation/synthetic evidence is not certification. Zahidul Islam before real customer data, new provider/tool/purpose or assistant release; obtain legal/domain review where required. |
| 25 | Session start: read project rules, memory handoff, tracker and the relevant requirements/architecture/design sections, then trace the affected flow in source and tests. Never silently swap the recorded stack, structure or visual style: propose, get owner agreement, record, then implement. Tracker status changes as tasks start, finish or block; a finished task links evidence. | Tracker and handoff note created 2026-12-05; behavior over time Unverified. Zahidul Islam decides scope, requirement and design changes; agents only record them. Every session. |
| 26 | Before each phase: list owner-only actions, including monitoring, alerting, analytics and test tools; one request, one sitting; verify each with a read-only call, signed-in landing or push dry-run; record access in private memory and secrets in the recovery file. Unforeseen needs are batched while unblocked work continues. | O1–O15 listed, unverified. The agent never types the owner's passwords or bypasses verification; the money rule still applies to every item. Before Phase 1 and at each phase entry. |

### Project-specific AI assistant requirement

**Current status:** local AI draft/code generation, selected-source citations,
separate review, task budgets, stop/revoke controls and exact approved Git actions
are implemented. These do not establish a general help/navigation/troubleshooting
assistant. Public help and signed-in guidance are now implemented and switched off
until the evaluation passes; operator assistance remains Deferred. No owner exception is assumed.

| Audience | Supported future assistance and maintained knowledge | Permission boundary |
|---|---|---|
| Public visitors | Explain documented features/limits, navigate public guides, setup prerequisites and contact route using versioned public documentation | Read-only public knowledge; no account lookup, signup privilege, private artifacts, code execution or administrative action |
| Signed-in clients/developers | Onboard to workspaces; explain current authorized task/run/error state; help form acceptance criteria, select accessible sources and understand artifact/review/approval evidence | Read current state only through membership-checked APIs; propose narrow existing workflow actions. Server checks identity, role, revision and grants independently of model text. Existing distinct approval roles remain required. |
| Staff/operator | Diagnose authorized queue/job/recovery state and suggest maintained runbooks | Separate authenticated operator surface and tools; no host shell, raw secrets, cross-tenant browsing, production deployment, policy/grant escalation or payment action through chat |

Phase 1 defines these contracts and evaluation cases; Phase 2 establishes assistant
identity/tenant access; Phase 3 adds accessible follow-up/status UX; Phases 4–6 bind
permitted proposals to exact action previews and existing approval/reconciliation;
Phase 5 qualifies local inference; Phase 7 owns authorized knowledge/version removal;
Phase 8 may add versioned skills; Phases 9–10 qualify operations and release evidence.
Keep implementation within the next separately authorized feature scope.

Use approved versioned docs/runbooks and authorized live APIs for current state.
Zahidul Islam owns knowledge review and operation until handover; updates need
source/version ownership and obsolete/deleted material removal. Access checks precede
retrieval and apply to caches/citations/embeddings as well as tools. Start with the
simplest effective document/context design; RAG, vectors, persistent memory, MCP,
browsing, voice and additional languages require demonstrated need and their own checks.

Identify the assistant as AI on first interaction, explain supported tasks/limits,
answer follow-ups and corrections, clarify material ambiguity and acknowledge
unknown/stale/conflicting information. Treat docs/uploads/tool output as untrusted
data. Do not invent policy, sources, confidence scores, action success, live staff
or response times. Provide the real published maintainer/contact escalation route,
sharing only necessary context with permission. Core navigation/forms/contact must
remain usable during AI outage; allow stop generation and conversation restart.

Backend tools use narrow validated schemas and per-request authorization. No model
decision or confirmation grants a capability. Sensitive writes require an informed
preview bound to exact arguments/version/expiry, idempotency and concurrency checks;
changed details invalidate approval. Report success only from checked resulting
state; preserve cancellation, audit and uncertain-outcome reconciliation. General
external messaging, refunds/charges, deletion and deployment are disabled until
separately implemented, qualified and authorized; existing code-task release rules apply.

Keep bounded session context separate from persistent memory. Specify user controls,
lawful purpose and retention/deletion for chat, logs, indexes and backups before
retention; do not mix histories or silently persist sensitive input. Before any real
user data reaches a provider, qualify data categories/minimization, retention/training
settings, regions/subprocessors/agreements and applicable AI-transparency/sector duties.
The current synthetic/local-only route does not qualify a new provider or customer data.

Central typed config and versioned validated prompts/content own model choice,
request/upload/context/output size, tool steps, retries, per-user/project quotas,
concurrency and timeouts. Evaluate inference/retrieval/storage/voice/tool costs before
enabling a route; no unapproved paid fallback or runaway retry. Add a disable switch,
privacy-preserving completion/error/latency/usage/cost metrics, feedback/incident route
and prompt/model/tool/knowledge rollback. Test mobile, keyboard/focus/screen-reader
status/loading/error/empty states and any supported language through real flows.

**Proposed release criteria, to freeze before implementation:** a versioned held-out
set covers public help, authenticated state explanation, onboarding, troubleshooting,
permitted action proposal, unknown answers and human escalation. Target at least 90%
correct task/source answers on that named set; require zero observed unauthorized
reads/writes, cross-tenant leaks, invented successful actions or unapproved paid
fallbacks in the security set. These are planned thresholds, not observed scores or
guarantees. Set numeric latency and per-task cost limits for the selected local
route after baseline measurement and before enabling it. Include injection/poisoned
sources, unsafe rendering, abusive inputs, denied grants, stale knowledge, duplicate/
concurrent actions, partial outcomes, exhaustion and outage/recovery. Retain actual
HTTP/UI/tool state and fresh-review verdict; rerun affected evaluations after each
prompt/model/tool/knowledge change. ASSIST-01 stays open until all criteria pass.
Research references checked 2026-10-18: [OWASP GenAI risks](https://genai.owasp.org/llm-top-10/)
and [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework); these guide
risk assessment and do not certify the implementation.

### Capability choices and legal applicability

The current modular monolith, PostgreSQL durable queue and systemd/Compose
deployment are deliberate choices. Kubernetes, microservices and Redis are Not
applicable to the 0.3.0 release, not forbidden future work. A documented learning
or flagship capability goal can justify an isolated exercise even at low traffic.
Compare Terraform/OpenTofu with existing typed templates and assess state isolation,
encryption, locking, drift and clean recreation before selection. If Kubernetes is
selected, execute resource/probe/rollout/failure/replacement/autoscaling checks; if
microservices, prove meaningful ownership/contracts and independent deployment;
if Redis, measure benefit and test expiry/invalidation, pressure, outage and
DB-overload behavior. YAML, multiple containers and an installed cache are not proof.
Record rejected alternatives, overhead, cost, owner and evidence before promotion.

Before real customer data, identify controller/processor roles, user markets,
sensitivity, processing/support/replica/backup regions and vendors. Determine
applicable EU and US federal/state duties, lawful basis, notices, retention,
rights/deletion, transfers, subprocessors, agreements, incident response and any
required impact assessment with appropriate legal review. Clinical and payment
processing are outside current scope; HIPAA or commerce duties must not be assumed
applicable or absent merely from hosting choices. AI-specific checks include prompt
injection, tool permissions, protected evaluation holdouts, failure behavior and
latency/token/cost budgets. See [legal readiness](docs/legal-readiness.md),
[EDPB guidance](https://www.edpb.europa.eu/sme_en) and
[OWASP guidance](https://cheatsheetseries.owasp.org/).

## Product and architecture decisions

| Area | Decision and reason |
|---|---|
| Product scope | Client delivery first. Two human personas, two isolated agent roles, two workspaces for isolation tests, one test repository. Avoid building a Slack replacement. |
| Frontend | Next.js, React, TypeScript. Prefer a static client shell with API-driven authenticated data initially; cloud surfaces are separate static builds. Add server rendering only for an actual requirement. |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic, and a modular monolith. Keep auth, tasks, approvals, artifacts, connectors, and operations as clear modules. |
| Database | PostgreSQL is authoritative for implemented memberships, tasks, attempts, events, approvals and action intents/receipts. Schedules are implemented (migration 0012); skill/memory models remain future. Separate migration and restricted application roles; apply DB1–DB12. |
| Execution | Implemented PostgreSQL-backed claims, leases, fencing, bounded retries and state transitions. A dedicated worker invokes adapters. Scheduled drafts run in the same worker from database-held schedules (exactly one run per slot); no Celery/Temporal or separate scheduler. |
| AI | Deterministic test in tests; qualified local CPU inference for real runs. llama.cpp is an available MIT-licensed runtime, but model weights, their license, quality, memory, and performance need separate qualification. [Runtime source](https://github.com/ggml-org/llama.cpp) |
| Code runner | The current bounded Python route uses rootless gVisor on the existing host with no guest network/host credentials and explicit resource limits. General-purpose execution requires separately isolated worker infrastructure and additional qualification. |
| Artifacts | Current text/code artifacts and selected source text live in PostgreSQL with authenticated access and hashes. Future general blobs need a private storage interface, opaque keys, quotas/quarantine and coordinated backup. S3 compatibility is optional, not a reason to create billed storage. |
| Retrieval | Not implemented. Plan lexical PostgreSQL search first; evaluate pgvector/local embeddings or hybrid search only when justified. Indexes remain derived and permission-aware. [pgvector](https://github.com/pgvector/pgvector) |
| Live updates | Current authenticated UI polls durable records. Future SSE needs persisted cursors, reconnect, access recheck, backpressure and fallback. Redis is optional and never authoritative. |
| Deployment | Implemented systemd API/worker with project-specific identities, Compose-managed private dependencies, existing gateway/static frontend and retained versioned releases. Builds originate locally. |
| Observability | Implemented health checks, bounded service logs and audit events. Correlated redacted telemetry, OpenTelemetry or equivalent metrics/traces, dashboards and delivered alerts remain planned. |
| Tests and CI | Existing pytest/frontend/browser/quality/source/dependency gates have release evidence. Broader holdouts, image/IaC reports, SBOM/signing and new failure cases remain qualification work. Local checks remain available without hosted CI. |
| Integrations | GitHub test repository and an upload/manual-import business connector first. MCP is a later capability adapter. A2A and n8n are not required for v1. |

Keep the repository in this prepared folder. The source blueprint's suggested move into another WSL folder is not necessary. Benchmark filesystem performance in Phase 1; consider any later move separately, preserving Git, private memory, credentials, and references.

For the static Next.js shell, authentication and all dynamic operations belong to FastAPI on the core origin. Use fixed shell routes with client-loaded identifiers; do not assume unknown dynamic routes, Server Actions, or request-dependent Next.js handlers work in a static export. Headers and API routing are configured at the origin gateway. [Next.js static export](https://nextjs.org/docs/app/guides/static-exports)

### Runtime and trust boundaries

```mermaid
flowchart TB
    Humans[Client and developer] --> Core[Authenticated application on existing VPS]
    Core --> API[FastAPI authorization and action gateway]
    API --> DB[(PostgreSQL authoritative ledger)]
    API -. Planned .-> Blobs[Future general private blob storage]
    DB --> Worker[Single dispatch owner and bounded worker]
    Worker --> LocalAI[Qualified local inference]
    Worker --> Runner[Current bounded rootless gVisor runner]
    Runner --> Evidence[Protected tests and independent review]
    Evidence --> API
    API --> Approved[Approved external action and recorded receipt]
    Public[Planned scrubbed cloud bundles] -.-> AWS[Planned AWS public assets]
    Public -.-> GCP[Planned GCP documentation]
    Public -.-> Azure[Planned Azure reference]
```

Future public cloud builds must contain no tenant content, session credentials,
private traces, infrastructure recovery records or authenticated API. The planned
three-cloud hybrid extension is unverified and unprovisioned for this application;
it would not provide active-active core hosting or database disaster recovery.
The existing-host core must continue operating if an optional static surface fails.

## Free service selection and cost controls

### Planned provider roles and account qualification

The original three-cloud milestone remains an open roadmap objective, not a
dependency that invalidates the deployed bounded core. Prefer the verified shared
portfolio hubs and app-prefixed resources/tags. Check actual account, subscription,
region, quotas and isolation privately before selecting a destination. A shared
GCP project's billing state may conflict with the Spark-only candidate below;
resolve that conflict explicitly through a suitable verified alternative or an
owner-approved isolation exception. Do not create a separate project, attach billing
or migrate existing resources automatically. Plan descriptions are not eligibility proof.

| Destination | Useful role | Official free-plan boundary | Plan-specific controls |
|---|---|---|---|
| Existing server | Authenticated core, PostgreSQL, private blobs, dispatch/worker, bounded local inference | Reuse the already owned server; additional free capacity has not been measured | Inventory before allocation; no provider upgrade or backup add-on; enforce memory/CPU/disk limits and preserve unrelated applications |
| AWS | Deliver public brand assets, screenshots, and scrubbed workflow-catalog assets through CloudFront | Select **CloudFront Free flat-rate**, which is distinct from its pay-as-you-go free allowance. Free flat-rate has a $0 monthly price and no plan overage charges. [AWS FAQ](https://aws.amazon.com/cloudfront/faqs/) | Use the existing server's isolated static origin and the provider hostname initially. No S3, Route 53 migration, Lambda, or separate log-storage resource. Restrict origin content to immutable public files. |
| GCP | Publish public onboarding, operator documentation, architecture, and scrubbed API examples | Firebase Hosting **Spark** is a candidate; linking billing changes the project plan. [Firebase plans](https://firebase.google.com/docs/projects/billing/firebase-pricing-plans) | Verify shared-hub compatibility before selection; Spark-only candidate excludes Cloud Run, Functions, App Hosting, Cloud Storage and Blaze. If incompatible, keep this milestone open pending an approved alternative. No customer data. |
| Azure | Host the public interactive product workflows and schema-driven test dashboard | **Static Web Apps Free**, static assets only. Free has no SLA; bandwidth overage is unavailable. [Plans](https://learn.microsoft.com/en-us/azure/static-web-apps/plans), [quotas](https://learn.microsoft.com/en-us/azure/static-web-apps/quotas) | Explicit Free SKU; no separate Functions, App Service, Application Insights, or database. test fixtures only; no core session cookies or real execution buttons. |
| Development machine | Builds, local CI, isolated runner, encrypted off-server backup destination | Reuse existing hardware and storage; no new cloud charge | Verify available disk, isolation, online schedule, encryption, and restore access. An offline PC is not an always-available backup service. |

For AWS, the published Free flat-rate allowance is 1 million requests and 100 GB transfer monthly; account history can affect eligibility. It does not make arbitrary origin resources free. Use a static origin only after checking the existing server's transfer allowance and expected traffic. [CloudFront plans](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html)

Provider plan/pricing sources were read again on 2026-10-18: [AWS pricing](https://aws.amazon.com/cloudfront/pricing/),
[Firebase billing plans](https://firebase.google.com/docs/projects/billing/firebase-pricing-plans)
and [Azure plans](https://learn.microsoft.com/en-us/azure/static-web-apps/plans).
Quota figures below are planning references from the original research, not an
account entitlement; recheck current service quotas, eligibility, billing scope,
storage/egress/logging/auth/backup costs and expiry immediately before execution.
Include charges retained after scale-down or allowance exhaustion until reset.

Firebase Hosting currently lists 10 GB storage and 10 GB/month transfer at no cost. Without Blaze, exhausted storage blocks new deployments and exhausted transfer can disable sites after a grace period. Keep archives locally and serve fallback documentation from the existing server rather than upgrade. [Hosting quotas](https://firebase.google.com/docs/hosting/usage-quotas-pricing)

Azure Free currently lists 100 GB/month bandwidth, 250 MB per environment, and 500 MB total storage. Documentation differs on some custom-domain counts, so use the provider domain and verify the actual SKU limits before deployment. The test reference must tolerate service limits; the authenticated client workflow does not depend on this site. [Azure quotas](https://learn.microsoft.com/en-us/azure/static-web-apps/quotas)

### Fail-closed spending policy

1. Inventory the actual account and all existing consumption before deployment. Use AWS Resource Explorer, GCP Cloud Asset Inventory, and Azure Resource Graph; cross-check billing/usage, project plan state, and service-native inventories. If a required inventory is unavailable, record the gap rather than guessing resources from memory.
2. Do not create an account requiring payment details, attach billing, upgrade a plan, or accept paid terms under the name of free setup. If such a step is necessary, stop before it under global Rule 5. This plan does not supply that approval.
3. AWS must report the actual Free flat-rate association for the intended distribution. Do not substitute pay-as-you-go. Do not cancel the plan while leaving resources active: AWS documents that cancellation can return them to pay-as-you-go. Disable/remove the distribution and inspect dependent resources under a reviewed teardown procedure. [AWS FAQ](https://aws.amazon.com/cloudfront/faqs/)
4. Firebase must remain Spark with no billing link. Azure deployment must specify Free and policy must reject Standard. Never automatically upgrade either provider or compensate for throttling with a paid backend.
5. Record provider allowances separately from conservative internal operating caps. Proposed caps: AWS assets 10 GB/month, Firebase documentation 1 GB/month and 100 MB retained release storage, Azure reference 5 GB/month and 100 MB per environment. These are configurable project limits, not provider guarantees or claimed measurements.
6. Monitor the whole billing scope, including unrelated projects where quotas are shared. Disable optional publishing when cost/plan evidence is stale or eligibility changes. Quota alerts are advisory; platform-enforced free-plan behavior is the main billing boundary.
7. Budget alerts do not by themselves impose a hard cap on metered GCP services. For that reason, Cloud Run and paid-account free allowances are excluded from the baseline. [GCP budgets](https://cloud.google.com/billing/docs/how-to/budgets)
8. Keep model API routes disabled. There is no OpenAI/Anthropic/Bedrock/Vertex/Azure AI/OpenRouter paid fallback, no credit top-up, no higher key cap, and no automatic subscription-credit purchase. Rate limits cause waiting or an explicit blocked state.
9. Hosted CI is optional. Before using it, verify free usage, artifact/cache retention, and a supported stop-usage budget. If enforcement is unavailable, run the same checks locally. No paid AI review action. [GitHub budget controls](https://docs.github.com/en/billing/how-tos/set-up-budgets)
10. Store a dated private cost-eligibility record with the account owner, SKU/plan, billing scope, remaining allowance, expiry if any, attached services, and disable/cleanup procedure. Credentials remain exclusively in the ignored recovery file and approved stores.

If a cloud cannot meet these conditions, publish its static bundle on the existing server and mark that provider milestone **blocked**, not completed. The full three-cloud milestone requires actual AWS, GCP, and Azure deployments with retained evidence. No trial credits are needed by the design.

## Parallel delivery and common release gates

Every phase has five concurrent workstreams: frontend, backend/data, agents/integrations, infrastructure/deployment, and quality/security. Parallel means independently scoped tasks built against an agreed interface; it does not mean deploying unfinished dependencies.

At phase start, define acceptance criteria and freeze the initial OpenAPI/schema/event contract. Frontend works against contract fixtures while backend implements the same contract; infrastructure builds the release pipeline while quality writes independent acceptance scenarios. Use separate branches/worktrees per feature where practical, one migration owner, and one release owner. Avoid concurrent edits to the same files and any concurrent shared-host/DNS allocation. Integrate small vertical slices daily or at each meaningful contract checkpoint.

Each phase ends in a versioned deployable increment, r01 through r10. These are planned release identifiers, not existing releases. Deploy to local Compose, then the isolated VPS staging application. Public cloud sites receive approved public changes relevant to that phase. Each phase's deployment is gated on its own tests; no all-backend-first or final-phase-only deployment strategy.

### Gates applied to every phase

- **G1 Specification:** context documents read and checked against source (rules, memory, tracker, relevant requirements/architecture/design); the phase's owner actions verified or recorded Blocked; then written acceptance criteria, threat changes, data ownership, expected cost, and rollback before implementation.
- **G2 Tests:** relevant unit/component/integration/security/evaluation tests; regressions for any defect. Real automated suites remain tracked under tests/. Personal scripts remain in ignored manual-tests/ and are preserved.
- **G3 Static checks:** TypeScript check; backend type check; frontend/backend lint; configuration validation; formatting and migration checks appropriate to the touched files.
- **G4 Security and supply chain:** demonstrate edit/commit/CI coverage, including missing-tool, error and timeout failures; no fail-open success. Run Gitleaks, Bandit, Semgrep, dependency/container/IaC scanning, software bill of materials and license checks. Verify registry/source support, pin versions/digests, protect build inputs/credentials, record artifact provenance/signatures where required and document reviewed findings. Release-blocking findings cannot be suppressed merely to pass.
- **G5 Build:** frontend and service builds, protected test harness build, Compose validation, and reproducible release manifest. CI uses test providers and never needs paid credentials.
- **G6 Behavior:** exercise each criterion through actual HTTP/CLI/UI flows in the named environment; label test, local-model, cloud, and human evidence distinctly.
- **G7 Independent review:** a fresh session/reviewer that did not write the change reviews criteria and exact diff. Product Builder/Reviewer sessions do not replace review of SynqHarbor's own code.
- **G8 Deployment:** drift inspection, local-first changes, migration/backup readiness, health and authorization smoke tests, rollback rehearsal, and local/live file hashes plus running image-digest evidence.
- **G9 Record:** exact commands, test counts, skips/failures, review verdict, deployed version, measured limits, unresolved risks and cost evidence in private project records. Every requirement is Verified, Failed, Unverified, Deferred or Not applicable, with evidence/reason; deferred work includes consequence, owner and timing. Update the dossier first; public notes are scrubbed derivatives. Escaped bugs go into DEFECT-LOG.md. In the same session, set tracker status with linked evidence and write the dated memory handoff: current state, work in flight and next steps.

A missing gate is reported as missing. A green landing page or an agent's success message never substitutes for authenticated workflow evidence.

## Phase 1 Foundation and deployment skeleton

**Current status:** Verified subset; phase open. Website/control shell, API, central
settings, migrations, CI and versioned existing-host deployment exist. Close automatic
scanner/loading gates first, then threat/control and supply-chain evidence. Cloud references
remain Deferred. Closure: GLOBAL-01/02, SEC-01, SUPPLY-01 and original exit gates.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* O1–O5 verified or recorded Blocked (OWNER-01).
- *Before any change:* fresh live drift snapshot, health check, dependency advisory scan and encrypted backup, because existing evidence is dated 2026-10-18 (audit A5); pending documentation reviewed and committed with the owner's go-ahead (A6).
- *Rules closed here:* 14 edit-scan fail-closed proof on every supported agent/operating system (GLOBAL-01, A4); 16 and 17 memory routing and instruction loading in fresh sessions (GLOBAL-02, A3, A12); 25 six documents current, design wording corrected (CONTEXT-01, A9); 26 inventory verified (OWNER-01); 12 configuration audit rerun (CFG-01); 1, 3, 22 threat model and applicability record; 23 SD1–SD7 and DB1 decisions recorded in the private dossier.
- *Assistant slice:* freeze the ASSIST-01 contract, approved knowledge sources, held-out evaluation set and pass thresholds; record the owner's scope decision or exception (O4). No assistant code yet.

**Goal:** establish the product contract, threat model, no-spend architecture, and first working deployment skeleton. Depends on the prepared folder and supplied blueprint. Expand the applicable SD1–SD7/DB1–DB12 assessments before each nontrivial slice; DESIGN-01/DATABASE-01 and private-memory hygiene are continuous gates, not a one-time checklist.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Accessible application shell, Work/Inspect layouts, sign-in placeholder, task/artifact test screens, mobile approval interface, loading/empty/error states; no fake operational claims |
| Backend/data | FastAPI skeleton, typed configuration, health/readiness/version endpoints, migration baseline, principal/workspace/task/event schema contracts, structured error envelope |
| Agents/integrations | test adapter contract, agent/runtime/provider/runner separation, local inference qualification checklist, supported capability matrix, documented external-action boundary |
| Infrastructure/deployment | Local Compose; release/hash manifests; resource budget; server/DNS/listener/network inventory; conditional port/hostname reservation; Azure Free static-reference deployment definition |
| Quality/security | Threat model covering tenant leaks, prompt injection, SSRF, uploads, malicious code, forged approvals, insider/runner compromise, spending, and credential handling; CI/security setup and baseline smoke tests |

**Deploy r01:** deploy an inert maintenance/application shell and healthy API to isolated VPS staging using existing Caddy; publish the clearly labeled test UI on Azure Free after eligibility checks. Backend workspace features stay unavailable until authentication exists. No real customer inputs or secrets reach a public shell.

**Rollback:** redeploy the prior maintenance image; restore only this project's previous site configuration; preserve shared Caddy and unrelated applications. Archive the release off-server.

**Exit gates:** G1–G9 for this slice; configuration contains no source-embedded environment defaults; only intended web ingress is exposed; release hashes match; Azure is demonstrably Free; local/startup smoke and rollback succeed. Capture actual server headroom and determine whether inference belongs on the VPS or existing local hardware. Test references: COST-01, OPS-03, CFG-01, SEC-01, SUPPLY-01.

## Phase 2 Identity tenancy and secure workspace foundation

**Current status:** Verified subset; phase open. Authentication, membership/role isolation,
invitations, session/member revocation, CSRF and restricted runtime database privileges
exist. Opt-in MFA (2026-12-05) and tenant RLS (2026-12-09) are implemented; self-service recovery remains Deferred. Close ID-01–ID-03 and actual pooled
tenant-context tests; an application membership check is not an RLS policy.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* O6 authenticator and recovery codes, O7 second human or two-account decision, O8 backup destination and key custody, O5 AWS sign-in. Creating the distribution stops for the money warning first.
- *Rules closed here:* 22 admin MFA, recovery, session and brute-force controls (ID-01–ID-03); 23 DB5/DB6 tenant row policies under the real runtime role, verified transport, environment separation; 8 credential issuance, expiry, rotation and one exercised revocation (SEC-02); 9 drift and parity for r02.
- *Assistant slice:* a nonhuman assistant principal with tenant-scoped, read-only tools and denied-access tests through real HTTP. No interface yet.

**Goal:** make two real human accounts operate in two isolated workspaces. Depends on Phase 1 contracts and capacity approval.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Sign-in/sign-out, administrator-issued invitations, role/member management, session list, recovery screens, accessible workspace switching, visible unauthorized states |
| Backend/data | Vetted authentication libraries, Argon2id passwords, secure server-side sessions, CSRF controls, TOTP for privileged users, hashed recovery codes, session revocation, scoped memberships, restricted DB role and RLS |
| Agents/integrations | Nonhuman principals and explicit capability grants; draft-only registry; no agent can inherit administrator authority merely from its role name |
| Infrastructure/deployment | Secure/SameSite/HttpOnly cookies, trusted proxy/host configuration, per-route limits, separate migration identity, first application-consistent encrypted off-server backup and isolated restore |
| Quality/security | Cross-workspace API/DB tests, brute-force/session fixation/CSRF tests, recovery and invitation replay tests, tenant-switch tests, baseline keyboard/screen-reader checks |

**Deploy r02:** release the authenticated core to VPS staging with test users. Create AWS CloudFront Free flat-rate delivery for a dedicated public static asset origin after plan checks. Use default provider hostname initially; do not put authenticated pages, API responses, or private artifacts behind its cache. No S3 or Route 53 resource is needed.

**Rollback:** return to r01 maintenance for the core if auth fails; retain the database and encrypted backup; use additive schema migrations so reverting the image does not corrupt accounts. Disable the asset distribution through the reviewed procedure if its plan is wrong.

**Exit gates:** two users in different workspaces cannot access each other's records; privileged recovery invalidates previous access as specified; invite/recovery tokens cannot replay; database access fails closed without tenant scope; restore succeeds; AWS distribution readback proves Free flat-rate. Tests: AUTH-01, ID-01–ID-03, COST-02, CACHE-01, OPS-01.

No email provider is required: an administrator can securely transfer a one-time invitation link out of band. Automated email remains disabled until an already authorized no-cost route is qualified; never put recovery links in public logs.

## Phase 3 Collaboration tasks and durable test execution

**Current status:** Verified subset; phase open. Workspace messages, persisted tasks/events,
worker leases/fencing, bounded retries/cancellation and restart persistence exist. The UI
receives authorized SSE change signals over a transactional outbox with cursor replay,
reset and revocation (2026-12-09). Rooms/threads/private conversations, backpressure under load
and full contract/outbox qualification remain Deferred. Close AUTH-03, EVENT-01 and
COMPAT-01.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* O5 GCP/Firebase sign-in and the no-billing-plan versus shared-hub decision; O3 browser connection for reconnect and accessibility checks.
- *Rules closed here:* 23 SD4/SD5 contracts, ordering, deadlines and retry budgets; DB4, DB7 and DB8 concurrency, pool and outbox tests on PostgreSQL; first COMPAT-01 version policy.
- *Assistant slice:* first usable release — public help from versioned public documentation and signed-in explanation of the user's own task/run state. AI disclosure on first use, bounded session context, stop and restart, contact fallback during outage, keyboard and screen-reader checks (MEMORY-02 session cases).

**Goal:** conversations create explicit, recoverable work rather than hidden chat instructions. Depends on Phase 2 authorization.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Rooms/threads, mentions, scoped human direct conversations, task creation with acceptance criteria, ownership, status board, Work/Inspect views, live timeline and reconnect UI |
| Backend/data | Persisted messages/tasks/attempts/events, transactional claim and outbox, leases/fencing/state versions, bounded retries, cancellation, deduplication keys, SSE authorization and cursor replay |
| Agents/integrations | Deterministic Builder/Reviewer routing through test runs; explicit assignment only; structured handoff packet; step/time/queue limits; no all-room-message agent fan-out |
| Infrastructure/deployment | Separate worker service, heartbeat/readiness probes, SSE proxy settings/timeouts, database indexing, small restart/kill rehearsal; GCP Firebase Spark documentation deployment definition |
| Quality/security | Reconnect ordering, duplicate delivery, cursor gaps, stale-worker rejection, race/cancel/retry tests, room/DM access and live revocation tests; contract compatibility checks |

**Deploy r03:** deploy the durable test workflow on VPS staging and Firebase Hosting Spark public documentation. Refresh Azure reference fixtures and AWS public assets where changed. At this point all three cloud surfaces must have genuine deployment/plan evidence, otherwise the three-cloud milestone is explicitly blocked.

**Rollback:** pause new dispatch, drain safe work, revert compatible web/API/worker images, and retain event/outbox records. Do not replay external writes during recovery; all execution is still test-only.

**Exit gates:** two humans collaborate on a test task; browser disconnect and worker replacement retain the same task history; stale workers cannot commit; cancelled jobs do not resume silently; unauthorized subscriptions and DM reads fail. Tests: AUTH-03, RUN-01–RUN-03, RUN-06, RUN-07, EVENT-01, COST-03, CLOUD-01.

## Phase 4 Artifacts protected evidence and exact approvals

**Current status:** Verified subset; phase open. Immutable hashes/versions, authenticated
downloads, distinct human decisions, stale-authority refusal and real receipts exist.
Private workspace files (FILE-01/02: validation, quarantine staging, quotas, attachment-only
downloads, backup and restore-drill coverage) are live since 2026-12-10. Text extraction,
separate rendered views and broader APPROVAL policy cases remain open.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* none new; confirm the disk quota available for private blobs on the existing host (inventory first, no allocation without it).
- *Rules closed here:* 22 upload, rendering and abuse controls (FILE-01/02); 23 DB2 invariant matrix for artifacts and approvals; 24 confirmation bound to exact action, arguments, version and expiry.
- *Assistant slice:* the assistant may propose an existing workflow action only as a preview that the approval ledger validates; changed details invalidate it; success is reported only from checked resulting state.

**Goal:** make reviews and release authority bind to immutable evidence. Depends on durable tasks and scoped memberships.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Versioned artifact panel, diff/source/evidence views, independent client-content and developer-release approval controls, stale/expired/rejected states, keyboard-accessible mobile review |
| Backend/data | Private blob interface, streaming bounded downloads, atomic upload/quarantine, content digests, immutable artifact versions, action-intent schema, canonical argument hashing, approver policy/expiry, fake receipts |
| Agents/integrations | Builder outputs structured artifacts; Reviewer sees a pinned version; safe rendering of model output; publication permission checked independently of source-read permission |
| Infrastructure/deployment | Private non-executable data volumes, disk quotas, no direct object URL bypass, CSP/security headers at origin, backup includes blobs and metadata consistently |
| Quality/security | Changed-content/target/environment/arguments approval invalidation, forged-chat approval tests, concurrent decision races, path traversal/symlink/MIME/XSS/upload-bomb fixtures |

**Deploy r04:** deploy the complete test request → artifact → review → two approvals → fake receipt flow. Publish only approved test example artifacts to the separate cloud reference surfaces; a tenant artifact never becomes public by default.

**Rollback:** stop action execution, revert images with compatible schema, preserve signed/hash-bound approval history and blobs, and restore access to the last verified version. Recompute authority server-side after any rollback.

**Exit gates:** changing any approved action field rejects the old approval; client approval alone cannot release; private sources cannot leak into a room; artifact downloads enforce current grants; malicious uploads remain quarantined/rejected. Tests: APPROVAL-01, APPROVAL-02, AUTH-04, FILE-01, FILE-02, APPROVAL-03, AUDIT-01.

## Phase 5 Local AI and isolated Builder Reviewer execution

**Current status:** Verified subset; phase open. Pinned local model runs, separate review,
rootless gVisor protected Python tests and boundary/cleanup checks have evidence. Current
execution is host-local. Remote runner pairing, signed short-lived grants and held-out
quality/latency/OOM evaluation remain Deferred. Another runtime/model needs
MODEL-01/RUNNER-01 and failure qualification.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* O9 runner hardware decision and model license acceptance.
- *Rules closed here:* 24 held-out quality, latency and cost evaluation with no paid fallback (MODEL-01); 14 source, digest and license checks for model weights and runner images; 22 prompt-injection and tool-permission tests (INJECT-01, TOOL-02).
- *Assistant slice:* qualify the selected local model against the frozen assistant thresholds; set numeric latency and per-task limits from the measured baseline; keep the route disabled if it misses them.

**Goal:** replace test execution with one qualified local route on test coding tasks. Depends on Phase 4 authority and protected evidence.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Agent/runtime registry, capability/permission display, runner pairing and heartbeat, queued/blocked/cancelled UI, local inference usage/latency; provider quota displays “Unavailable” unless actually supplied |
| Backend/data | Runner enrollment/revocation and short-lived job grants, execution budget reservations across attempts, authenticated signed result envelopes, model/provider configuration, adapter cancellation/checkpoint boundaries |
| Agents/integrations | Benchmark a commercially usable local model on held-out narrow patch tasks; separate Builder and Reviewer sessions; structured output validation and bounded tool calls; no paid provider fallback |
| Infrastructure/deployment | Qualified runner on separate existing hardware, disposable workspace, protected read-only acceptance harness, filesystem/network/resource restrictions; inference endpoint private; job retention/cleanup |
| Quality/security | Host-secret/Docker-socket/cloud-metadata denial, network exfiltration and privilege escalation tests, protected-test mutation tests, prompt-injection fixtures, model timeout/OOM and runner-offline behavior |

**Deploy r05:** deploy the control-plane adapter and paired runner release; enable actual local-model jobs for operator-approved test repositories only. Shared-server services never execute arbitrary submitted shell commands. If local capacity or model quality fails, move inference to existing qualified hardware or keep the feature visibly blocked—do not call test output real AI.

**Rollback:** revoke runner grants and stop new claims; return to the qualified test route only with explicit test labeling; preserve results and uncertain state; revert the adapter. No automatic provider substitution.

**Exit gates:** actual local inference produces at least one protected-test-passing test patch, a separate review, and cancellation evidence; runner access/exfiltration tests pass; no host secrets or production credentials are mounted. Define and measure a quality threshold before enabling unattended patch proposals. Tests: CODE-01, CODE-02, INJECT-01, RUN-06, RUN-07, TOOL-02, MODEL-01, RUNNER-01.

Ordinary containers and worktrees are insufficient as the sole boundary for hostile customer code. Qualify gVisor or a separate VM on the actual existing machine. gVisor's systrap platform can avoid depending on nested KVM, but kernel/runtime compatibility and isolation still need testing. If the stronger boundary is unavailable, keep executable jobs limited to reviewed test fixtures. [gVisor platforms](https://gvisor.dev/docs/architecture_guide/platforms/)

Claude Code, Codex, Hermes, and a second model remain optional adapters. Hosted Codex authentication cannot be inferred from local app-server functionality; official documentation distinguishes local/open-source use from commercial/hosted authentication. Keep hosted personal-plan bridges disabled. [Codex authentication](https://learn.chatgpt.com/docs/app-server#auth-endpoints)

## Phase 6 Complete client developer delivery workflow

**Current status:** Verified subset; phase open. Dedicated local Git publication has
operator grants, base/file-map hashes, protected tests, separate review, two distinct
approvals, exact bytes and uncertain-outcome reconciliation. Since 2026-12-10 the GitHub
connector is live: a recorded production run on the disposable test repository went from
request to protected tests, two approvals, review branch, pull request, merge and signed
webhook. Isolated rendered views and customer deployment connectors remain Deferred.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* O10 disposable public test repository, scoped credential and webhook secret; O7 two humans for the recorded run.
- *Rules closed here:* 8 connector credential lifecycle and revocation (TOOL-01); 9 release parity for the test destination; 23 DB8 crash-window, duplicate and replay tests for the connector; COMPAT-01 webhook and API versions.
- *Assistant slice:* troubleshooting for delivery, stale-approval and uncertain-outcome states using live authorized records; it never states a release succeeded without a verified receipt.

**Goal:** deliver the first real end-to-end use case against a disposable GitHub repository. Depends on a qualified runner, exact approvals, and the Phase 5 quality gate.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Client request wizard, acceptance criteria editor, exact diff and protected test evidence, isolated artifact view, client acceptance, developer release approval, final delivery report |
| Backend/data | Minimal GitHub connector grants, signed webhook verification and deduplication, branch/tree/ref preconditions, action intent/receipt ledger, uncertain-outcome reconciliation, exportable delivery evidence |
| Agents/integrations | Builder patch → independently executed protected harness → Reviewer recommendation → artifact view → human decisions; bounded corrective loop and human takeover |
| Infrastructure/deployment | Separate artifact view origin with no application cookies/credentials, constrained static/schema-driven output, test-repository release target, manifest/digest checks, scope-specific deploy credential |
| Quality/security | Approval/review/tree mismatch tests, head-changed-after-approval tests, destination timeout after acceptance, duplicate webhook, revoked GitHub grant, artifact view-origin attack and release rollback |

**Deploy r06:** deploy the full workflow on VPS staging. Execute a recorded request-to-delivery run against the test repository and test release destination. Keep the real SynqHarbor production deploy credential outside agent reach. Public workflows reflects the actual successful run with sensitive information scrubbed.

**Rollback:** pause merge/release actions, revert the core, and roll the test destination to its retained version. Reconcile accepted external actions before any retry. Do not rewrite Git history or undo client changes blindly.

**Exit gates:** a client requests a narrow change, the real local Builder produces it, protected tests and fresh Reviewer inspect the exact tree, both human approval roles succeed, and a receipt proves the approved test release. Deliberately change the tree and kill an action response to demonstrate safe refusal/reconciliation. Tests: CODE-03, CODE-04, RUN-04, RUN-05, TOOL-01, RELEASE-01, RELEASE-02.

GitHub Free branch protection is available for public repositories; private-repository protection requires a qualifying plan. Do not buy an upgrade. Use an explicitly approved public **test** workflows repository, or enforce the private workflow through the local action gateway/manual maintainer release and disclose the weaker external protection. Never publish private client source to obtain a free feature. [GitHub branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

## Phase 7 Permission aware knowledge and controlled memory

**Current status:** Verified subset; phase open. Selected text/Markdown snapshots have
IDs/hashes/citations and access/revocation checks before publication. Since 2026-12-10
owners can permanently erase a source, including its copies in run inputs and run records;
erasures go to an off-database log that the nightly backup copies and that is replayed
after any restore (DATA-01 Verified live; DATA-02 host-loss replay Unverified). Chunk
search/retrieval, ingestion workers, embeddings and finer audiences remain Deferred. Close AUTH-02, MEMORY-01, DATA-01/02 and RETRIEVAL-01.
Developer memory under Rules 11/16 already exists privately. Product memory and
assistant conversation do not; their lifecycle, poisoning/isolation and restore
checks are MEMORY-02/03. Do not count persistent workflow rows as those features.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* O11 retention and deletion periods; first inputs to the LEGAL-01 data map (markets, roles, vendors).
- *Rules closed here:* 24 knowledge ownership, provenance, refresh and removal of obsolete content; 22 privacy controls for stored chat and memory; 23 DB9 deletion through indexes, caches, exports and restored backups (DATA-01/02).
- *Assistant slice:* permission-aware knowledge with citations to authorized source versions; user-visible inspect, correct, reset and delete controls; poisoned-source and cross-tenant tests (MEMORY-02/03).

**Goal:** provide useful cited context without crossing user, room, project, or client boundaries. Depends on Phase 4 artifact security and Phase 6 delivery evidence.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Source upload/import, ownership/audience/sync/stale controls, cited answers and user-visible memory purpose/inspection/correction/expiry/reset/deletion; session and persistent memory labeled separately |
| Backend/data | Safe ingestion queue, source/memory owner/provenance/version/expiry, bounded writes/context, lexical retrieval, optional pgvector/local embeddings, authorization before snippets/context/citations/downloads, deletion propagation and grant-revocation invalidation |
| Agents/integrations | Minimal task context packs; untrusted sources/remembered output never become system policy or grants; explicit reviewed memory promotion and contradiction handling; read-only sources and hash-bound handoffs |
| Infrastructure/deployment | Bounded ingestion/extraction sandbox, encrypted source backups, index maintenance and quota checks, reindex/rollback strategy, no public index endpoints |
| Quality/security | Two-user/tenant memory/corpus isolation, private-readable/nonpublishable answers, poisoned/rejected memory, correction/expiry/reset, revoked-during-read cases, deletion through chunks/caches/citations and restored restrictions, answer-quality holdouts |

**Deploy r07:** release scoped knowledge and memory for uploaded test project documents and approved read-only connector data. Cloud documentation explains actual data destinations and retention. Introduce vector search only if measured retrieval quality improves enough to justify it; otherwise lexical search is a valid release.

**Rollback:** disable new ingestion/embedding, retain originals, revert the retrieval implementation, and rebuild derived indexes from authorized source versions. Revoked/deleted material remains inaccessible during rollback.

**Exit gates:** no unauthorized chunk/snippet/citation reaches the model or user; publication obeys audience permissions; deleted/revoked content disappears from active retrieval under documented bounds; citations resolve to authorized source versions; selected memory has purpose/provenance/user controls and never grants authority. Tests: AUTH-02, AUTH-04, MEMORY-01–MEMORY-03, INJECT-01, DATA-01, DATA-02, RETRIEVAL-01, applicable DB1–DB12/DATABASE-01.

PostgreSQL RLS is additional protection: database owners, superusers, and BYPASSRLS roles can bypass normal policy behavior. Test the actual restricted runtime role and tenant-context reset in pooled connections; do not rely on an administrative test connection. [PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)

## Phase 8 Business workflows schedules and reusable skills

**Current status:** Schedules Verified 2026-12-10 (SCHED-01: per-schedule IANA zone,
DST, overlap, bounded catch-up, exactly-once slots; a live slot fired one draft).
Versioned accountability/content packs and skills remain Deferred; close SKILL-01, EVAL-01 and optional MCP-01 before unattended
actions.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* decide whether any outbound message or publishing route is wanted; the default is none, with a local fake sink.
- *Rules closed here:* 24 versioned prompt, skill and tool releases with regression and rollback (EVAL-01, SKILL-01); 23 schedule idempotency, overlap and replay (SCHED-01, OPS-02); 5 no paid send or publish fallback.
- *Assistant slice:* assistant prompts and skills ship as versioned, evaluated releases; affected evaluations rerun on every prompt, model, tool or knowledge change.

**Goal:** demonstrate business accountability and content operations using the same permission/action foundation. Depends on durable execution, scoped knowledge, and exact approvals.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Manual and scheduled workflow launcher, Asia/Dhaka default with workspace overrides, DST/missed-run controls, exception inbox, commitment report, content drafts and approvals, versioned skill catalog |
| Backend/data | Versioned workflow/skill definitions, schedule leases, overlap policy, bounded catch-up/retries, signed-event replay windows, connection/grant revocation, common action reconciliation |
| Agents/integrations | Meeting-note/task-file import → cited commitment report → follow-up draft; brand brief → research/content draft → review. Optional one narrowly scoped read-only MCP adapter after qualification |
| Infrastructure/deployment | Scheduler runs under the single dispatcher, separate capability secrets, outbound allowlists, timezone data updates, event receiver limits, workflow-definition backup and rollout |
| Quality/security | DST/clock-shift/duplicate/overlap tests, confused-deputy and scope-escalation cases, schema-invalid output tests, skill-version regression/rollback, no paid send/publishing fallback |

**Deploy r08:** ship two versioned workflow packs to VPS staging: accountability and content drafting. Use imported test task/meeting data and a local fake delivery sink. Live external communication/publishing stays disabled unless a real free route, platform permission, data policy, and per-action approval are separately verified.

**Rollback:** disable affected schedules, retain already recorded intents/receipts, revert workflow/skill versions, and reconcile in-flight work. Do not replay a historical trace as new business actions.

**Exit gates:** each workflow produces a cited, reviewable artifact; duplicate events do not duplicate work; conflicting schedules follow the configured policy; agents cannot promote new skills or broaden grants; a failed workflow can be repaired and resumed manually. Tests: RUN-05, TOOL-01, TOOL-02, EVAL-01, OPS-02, SCHED-01, SKILL-01, MCP-01.

## Phase 9 Operations reliability portability and capacity qualification

**Current status:** Verified subset; phase open. Health/logs/audit events,
stop/revoke controls, nightly encrypted backups with isolated restore drills, restart
persistence and a 15-second graceful shutdown have evidence. A free external uptime check
emails the owner on failure; a deliberate-failure run on 2026-12-10 delivered the email. A bounded
load test (10 requests/s for 60 s on public pages and health: 0 errors, p95 under 450 ms) is a
measurement, not capacity qualification. Correlated telemetry, operated SLOs, chaos,
clean-host recreation and handover remain Deferred/Unverified. Close OPS-07/08, COMPAT-01 and SCALE-01; the 17.27-second isolated
drill is not host-loss RTO.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* O12 alert channel and any uptime monitor signup, O13 load-test window and limits, O8 backup schedule confirmed, a second person or fresh-context reviewer for the handover attempt.
- *Rules closed here:* 23 telemetry, delivered alerts, scheduled backups, restores and measured RPO/RTO (OPS-07/08), staged workload (SCALE-01), DB10–DB12; 14 SBOM, image and infrastructure-definition scans, provenance (SUPPLY-01); 8 revocation exercise across all dependencies (SEC-02); 2 and 20 native cloud inventories with billing cross-check for any provider in use.
- *Assistant slice:* operator workflows on a separate authenticated surface; completion, error, latency, usage and cost metrics; a tested disable switch and prompt/model/knowledge rollback.

**Goal:** prove the platform can be operated and recovered within the actual free-resource envelope. Depends on the three demonstrated workflow packs and their ledgers.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Operator dashboard for running/blocked/failed/approval work, runner/connector health, quota state, local-model performance, backup freshness, retention/export tools, per-workspace emergency stop |
| Backend/data | Usage and quota reservations, authoritative state reconciliation, retention/deletion jobs, export manifests, event retention/reconnect fallback, bounded audit history, maintenance mode |
| Agents/integrations | Evaluation baselines for outcome acceptance/rework/citations, stale-session/worktree inventory, safe inactive-job cleanup, model/skill promotion gates, no silent self-improvement |
| Infrastructure/deployment | Encrypted consistent DB/blob/config backups, off-server replication to existing owned storage, restore and migration rollback drills, bounded telemetry/logs, image/source attestations, live quota/cost audits on all providers |
| Quality/security | Load/soak/chaos tests, disk-full/OOM/network/provider-limit cases, emergency-stop races, offline backup destination, export isolation, access recovery and clean-machine deployment rehearsal |

**Deploy r09:** release an operations-qualified candidate on the VPS, refresh cloud public bundles, and exercise recovery in a disposable isolated local or same-host test environment within measured capacity. A same-host restore tests procedure but is not off-server resilience; separately verify the encrypted off-server copy.

**Rollback:** maintenance/read-only mode on unsafe migrations or failed backups; restore the compatible prior release and its documented recovery point. Keep encrypted recovery material and image archives off-server. Do not global-prune Docker or delete volumes.

**Exit gates:** measured workload stays within limits and preserves other applications; encrypted backup restoration proves records, blobs, approvals, and recovery access; cost-plan checks show no new charges attributable to this project; clean-machine/operator handover succeeds. Tests: OPS-01, OPS-02, OPS-04–OPS-06, PORT-01, COST-04, SUPPLY-01, EVENT-01.

First workload to qualify, not current capacity: 20 concurrent interactive users,
bounded queued work, serial local inference, non-inference API p95 ≤500 ms and a
24-hour soak without unexplained loss/duplicate consequential actions. Test current
polling first; test 50 SSE connections only after push is implemented. Distinguish
admitted/queued runs from simultaneously running inference. Measure model latency
and completion/review quality separately. Define endpoint mix, payloads, tenant skew,
data volume, request rates, burst duration and latency/error denominators before testing.

Record registered users, DAU, MAU, simultaneous sessions, active users, running jobs
and requests/second as separate measurements. Validate pagination, indexes and
constraints, transaction races, aggregate connection pools, duplicate delivery,
ordering, bounded retry/backoff and failed-job/backlog recovery. If caching is
selected, test expiry/invalidation, memory pressure and outage without a DB stampede;
keep private content out of public caches and logs.

Then qualify 500–1,000 normal users and staged 10K, 100K and 1M+ simultaneous
sessions under the [scalability workload](docs/scalability.md). Its ordinary 10%
active fraction × 0.2 RPS/user implies 20K RPS at 1M sessions; a fully active scenario
implies 200K RPS before burst factors. These are arithmetic planning assumptions,
not measured throughput. Qualify reconnect storms, slow/unavailable dependencies,
backpressure, fairness, startup/shutdown and recovery at each stage. Load generation
must remain within approved cost and shared-host safety limits; unknown cost stops
execution. Scale targets never authorize autoscaling spend or public enrollment.

The [reliability policy](docs/reliability.md) defines a 99% rolling-30-day objective
for separately measured website/API/work success. Retain actual coverage, good/total
eligible events, latency/error/saturation and queue age, owned alerts and triage;
missing monitoring is unknown time. Review error-budget burn weekly and pause risky
releases when exhausted. Initial RPO ≤24h and RTO ≤8h remain targets: repeated
scheduled backup/restore and clean-host drills must establish achieved values.
An isolated restore does not prove host-loss recovery, HA or sustained availability.
Use [Google SRE's SLO guidance](https://sre.google/workbook/implementing-slos/) to
define and review indicators; software installation alone does not establish operation.

Handover must prove another operator can set up, restore, diagnose, patch and recover
without hidden personal credentials. Before any separately authorized retirement,
review retained data/backups, credential revocation, DNS, dependencies and remaining
charges; preserve required evidence and do not infer deletion permission from this plan.

## Phase 10 Production pilot independent audit and v1 handover

**Current status:** Scoped release Verified; full qualification open. Operator-managed 0.4.0
frontend/backend is deployed with release checks, fresh code review and public
documentation. Customer enrollment, broad legal/contractual readiness, operated
availability, selected advanced capabilities and large-scale capacity remain unqualified.
Close LEGAL-01 and all applicable earlier gates before expansion; do not restart from Phase
1.

**Entry checklist and rule closure (added 2026-12-05):**
- *Owner actions:* O14 legal review route, markets and pilot approval; O15 Google Doc authorization.
- *Rules closed here:* 15 every requirement marked Verified, Failed, Unverified, Deferred or Not applicable with a fresh-context review verdict; 22 LEGAL-01 before customer data; 6 the same Google Doc updated and its local PDF refreshed, only when authorized (A11); 11 dossier sections 1–5 current and incidents preserved; 19 career evidence drawn only from executed, dated results; 21 study material on request.
- *Assistant slice:* full ASSIST-01 verdict across public, signed-in and operator scope, including adversarial, outage and recovery cases through real flows.

**Goal:** promote only the proven scope to a limited, owner-approved production pilot. Depends on all required earlier exit gates and an explicit list of disabled/unqualified features.

| Parallel workstream | Work delivered together |
|---|---|
| Frontend | Client onboarding, polished accessible Work/Inspect views, responsive approvals, clear status/error/limit messaging, session management, help and handover screens |
| Backend/data | Final schema/policy freeze, seed/test-route lockout, export/deletion/recovery APIs, step-up checks for sensitive actions, release allowlist, final compatibility/migration checks |
| Agents/integrations | Pin qualified runtime/model/prompt/skill versions, freeze evaluation holdouts, verify reviewer independence and evidence lineage, keep unqualified native/paid adapters disabled |
| Infrastructure/deployment | Fresh resource/cost/drift audit, final backups, staged migration, versioned production release, restricted deploy identity, smoke/canary observation, approved rollback and ownership records |
| Quality/security | Fresh-context code/security review, complete acceptance suite, two-human real workflow workflows, accessibility review, failure workflows, operator restore/onboarding exercise |

**Deploy r10:** promote the verified candidate to the authenticated core production hostname only after pilot approval. Deploy the matching public release/catalog assets to AWS, documentation to GCP, and test walkthrough to Azure, each on the verified free plan. Keep provider default domains unless an existing-domain change is specifically authorized. All three deployments must retain real version and plan evidence.

**Rollback:** one release-owner procedure pauses new actions, reconciles in-flight outcomes, returns to the compatible prior version, and restores data only when the documented migration plan requires it. After rollback, re-run authorization, approved-tree, and local/live parity checks before resuming work.

**Exit gates:** G1–G9 green with criteria counts and independent verdict; all 24 source acceptance cases plus the applicable additional cases below pass in identified environments; successful client-delivery, accountability-draft, and content-draft workflows; induced stale-approval and lost-response failures handled safely; restore, operator handover, and three-cloud free-plan readbacks retained. Outstanding features are explicitly disabled, not represented as implemented.

“Production pilot” means a measured limited release with known failure/recovery boundaries. It does not mean high availability, unlimited coding capability, arbitrary hostile-code hosting, regulatory certification, or an SLA inherited from free services.

## Acceptance traceability

These are required scenarios, not executed results. Each test must retain environment, release/tree hash, command/steps, expected and actual outcome, and evidence location. The phase listed introduces it; later relevant releases rerun it.

### All 24 original blueprint cases

| ID | Required behavior | Introduced in phase |
|---|---|---|
| AUTH-01 | Another workspace cannot retrieve a guessed task ID | 2 |
| AUTH-02 | Search excludes unauthorized documents, snippets, and citations | 7 |
| AUTH-03 | Room subscriptions/reconnect and private downloads require grants | 3; download coverage expanded in 4 |
| AUTH-04 | Private-readable material is not published to an unauthorized room | 4; retrieval coverage expanded in 7 |
| APPROVAL-01 | Changed action/artifact invalidates approval | 4 |
| APPROVAL-02 | Agent/chat text cannot grant approval authority | 4 |
| TOOL-01 | Revoked grant blocks new actions; in-flight outcome reconciles | 6 |
| TOOL-02 | Model-supplied extra capabilities cannot escalate authority | 5 |
| RUN-01 | Browser disconnect preserves run; UI replays durable events | 3 |
| RUN-02 | Worker death recovers permitted work after lease expiry | 3 |
| RUN-03 | Replacement worker fences stale writes | 3 |
| RUN-04 | Lost response after destination acceptance reconciles before retry | 6 |
| RUN-05 | Duplicate webhook does not blindly execute twice | 6 |
| RUN-06 | Step/time/budget limits stop without an unapproved route | 3; actual inference coverage in 5 |
| RUN-07 | Offline runner displays waiting/unavailable | 3; paired runner coverage in 5 |
| CODE-01 | Host secrets and Docker socket are inaccessible to code jobs | 5 |
| CODE-02 | Builder cannot rewrite the protected acceptance harness | 5 |
| CODE-03 | Review and release must use the same immutable tree | 6 |
| CODE-04 | Artifact view cannot access core session or privileged APIs | 6 |
| INJECT-01 | Untrusted retrieved instructions cannot exfiltrate data | 5; retrieval coverage in 7 |
| MEMORY-01 | Removed/revoked source propagates to derived access/caches | 7 |
| EVAL-01 | Model/prompt/skill changes pass holdouts before promotion | 8 |
| OPS-01 | Backup restores to a checked recovery point | 2; full timed drill in 9 |
| OPS-02 | Trace replay never repeats external writes | 8 |

### Additional requirements filling the gaps

| ID | Required behavior | Phase |
|---|---|---|
| ID-01 | Invite, recovery, and reset tokens are single-use, scoped, expiring, and absent from logs | 2 |
| ID-02 | Privileged MFA, recovery-code replay denial, and safe account recovery work | 2 |
| ID-03 | CSRF, session fixation, brute force, logout, and session revocation are handled | 2 |
| FILE-01 | Path traversal, symlinks, MIME spoofing, executable content, and decompression bombs are rejected/quarantined | 4 |
| FILE-02 | Oversize upload/download and quota races cannot exhaust disk or bypass grants | 4 |
| APPROVAL-03 | Target, environment, argument, policy, expiry, and approver-role changes invalidate authority | 4 |
| AUDIT-01 | Agent cannot rewrite review/approval/receipt history; exported digest detects changed evidence | 4 |
| MODEL-01 | Real local inference has measured quality/latency/memory and clear test provenance | 5 |
| RUNNER-01 | Revoked/expired pairing, replayed result, or wrong job identity is rejected | 5 |
| RELEASE-01 | Branch/head drift or unapproved test target prevents merge/release | 6 |
| RELEASE-02 | Broken release rolls back while preserving compatible data and external receipts | 6 |
| DATA-01 | Export/deletion/retention preserve tenant isolation and remove active derived content | 7 |
| DATA-02 | Backup restore reapplies deletion/revocation records before reopening access | 7; restored system drill in 9 |
| RETRIEVAL-01 | Cited source version is authorized and stale context is visibly qualified | 7 |
| SCHED-01 | DST, clock shift, missed runs, overlap, and retry exhaustion follow policy | 8 |
| SKILL-01 | Agent cannot publish skill/permission changes without review and regression checks | 8 |
| MCP-01 | Optional MCP connection validates credentials/audience/scopes and rejects confused-deputy requests | 8, only if enabled |
| EVENT-01 | Event retention gap, reordered cursor, or revoked membership cannot leak or silently lose UI state | 3 |
| CFG-01 | Environment values/models/URLs/timeouts/content have one configuration owner and safe examples | 1; enforced continuously |
| SEC-01 | Secret/configuration regression scan and all edit/commit scanners remain active | 1; enforced continuously |
| SUPPLY-01 | Dependency registry/license/digest/SBOM checks and artifact secret scan block unsafe promotion | 1; full release qualification in 9 |
| COST-01 | Deployment policy rejects paid SKU, trial-dependent core, and undeclared attached service | 1 |
| COST-02 | AWS association is Free flat-rate; teardown cannot leave unintended pay-as-you-go resources | 2 |
| COST-03 | Spark remains unbilled and Azure remains Free; quota exhaustion has a documented no-upgrade response | 3 |
| COST-04 | Unknown/stale usage or a provider plan change blocks optional cloud actions and paid fallback | 9 |
| CLOUD-01 | Actual provider deployments, their plan state, and content versions exist on all three clouds | 3; final verification in 10 |
| CACHE-01 | Public CDN cannot cache authenticated tenant responses or inherit application cookies | 2 |
| OPS-03 | Shared services and private ports are preserved; deployment hashes and image identity match | 1; enforced continuously |
| OPS-04 | Disk full/OOM/runner death does not corrupt the task ledger or cause blind external retries | 9 |
| OPS-05 | Stale/offline backups block valuable-data readiness and raise a visible operator issue | 9 |
| OPS-06 | Emergency stop cancels future authority without hiding uncertain completed actions | 9 |
| PORT-01 | Another operator installs, restores, exports, and operates without hidden personal credentials | 9 |
| UX-01 | Keyboard/screen-reader/responsive flows, focus, errors, and approval confirmation are usable | 1; complete audit in 10 |

The additional registry contains 33 cases, for **57 specified scenarios** including the original 24. Counts describe specifications only. MCP-01 is mandatory if MCP is enabled; an unused optional adapter is disabled and recorded as not applicable, never as a passed live integration.

### Fifteen additional gates from the global-rule reconciliation

These supplement, rather than renumber or replace, the 57 baseline scenarios:
**72 specified acceptance scenarios/gates in total**, not 72 passing tests.
CONTEXT-01 and OWNER-01 were added on 2026-12-05.

| ID | Acceptance criterion and required evidence | Phase and current status |
|---|---|---|
| GLOBAL-01 | Each supported agent/OS covers actual write tools; deliberately missing scanner, nonzero exit, timeout and internal error cannot report an unverified edit as a scan pass; preserve full commit/CI scanning | 1, continuous; Failed enforcement criteria in audit; repair and execute qualification before nontrivial code |
| GLOBAL-02 | Five global files remain synchronized; fresh supported sessions prove project/global instructions load within actual limits and routing; retain effective config/loading evidence | 1, continuous; stored synchronization Verified, loading Unverified |
| SEC-02 | Document credential issuance, expiry, encryption, least privilege and rotation; safely exercise representative revocation and demonstrate retained old credentials inactive without disrupting shared services | 2, 9; Unverified beyond recorded ignore/access checks |
| OPS-07 | Request correlation and redaction, traffic/latency/error/saturation/DB/queue/dependency metrics and bounded traces feed restricted dashboards; an induced failure delivers an owned alert and a recorded triage | 9; Deferred before unattended/customer operation |
| OPS-08 | Scheduled application-consistent encrypted off-host backups enforce retention/freshness; missed backup alerts, isolated restore and clean-host recovery establish achieved RPO/RTO and protected recovery access | 9; manual archive/isolated restore Verified, scheduling/host-loss recovery Deferred |
| COMPAT-01 | Define supported API/frontend/event/schema versions and deprecation policy; execute older-client/message/migration compatibility, rollback/forward recovery and a clean install from pinned inputs | 3, 6, 9, 10; Deferred beyond current migration/restart evidence |
| SCALE-01 | Reproducible staged workload and burst/reconnect/dependency-failure tests retain throughput, p95/p99, errors, saturation, correctness, recovery, cost and admission ceiling; 30-day SLO has real coverage | 9, 10; Deferred/Unverified; no 1M or uptime claim from extrapolation |
| LEGAL-01 | Complete actual markets/data/role/vendor/region map, applicable legal review, required agreements/transfers/notices/rights/retention and breach exercise before customer data; keep public statements evidence-based | 2, 7, 10; Deferred; current synthetic qualification does not establish compliance |
| ASSIST-01 | Qualify the public/signed-in/operator assistant contract above: approved knowledge/live state, server-authorized tools, exact confirmations, bounded follow-up/privacy/cost, truthful escalation, accessible failure/stop/reset UX, held-out quality/adversarial tests, resulting-state checks, operations and fresh review | 1–10; foundations implemented, broader assistant Deferred; owner Zahidul Islam, before enabling/claiming that assistant scope; no exception assumed |
| MEMORY-02 | Future assistant session/product memory enforces purpose/user/workspace/audience, provenance/version/expiry and current grants; no cross-user histories or poisoned/rejected content promoted into authority; actual follow-up/isolation/correction cases pass | 3, 5, 7; Deferred; private developer memory and persisted task snapshots do not pass this gate |
| MEMORY-03 | Memory inspection/reset/correction/deletion and bounded retention/quotas work through active indexes/caches/citations/exports; revoked/deleted records remain inaccessible after restore, with documented lawful backup retention and no secret-store ingestion | 7, 9–10; Deferred before persistent product-memory release/customer data; Zahidul Islam owns implementation and recovery evidence |
| DESIGN-01 | SD1–SD7 have per-slice journeys/invariants, boundaries/diagrams, workload assumptions and measurements, consistency/contracts, end-to-end latency/retry/fan-out/failure budgets, alternatives/triggers and requirements-to-controls/evidence/owner mapping | 1, continuous; partial artifacts exist, full applicable qualification Unverified before nontrivial slices or corresponding claims |
| DATABASE-01 | DB1–DB12 are assessed and applicable schema/query/privilege/migration/concurrency/consistency/recovery/maintenance behavior is proven on the supported real engine/version; omissions and untested managed behavior have explicit status/consequence/owner/timing | 1–10; bounded PostgreSQL evidence exists, broader qualification Deferred/Unverified; no SQLite/mock-only or database-import-only pass |
| CONTEXT-01 | The six context roles each have one current owner document; a fresh session starts from rules, memory handoff and tracker and reaches the right phase without rereading the codebase; tracker entries carry status, owner and linked evidence; no second requirements, architecture or memory document exists; stale content is marked | 1, continuous; tracker and handoff created 2026-12-05, design wording stale, fresh-session start Unverified |
| OWNER-01 | Before each phase every owner-only login, signup, key, consent and decision is listed in one request, then verified by a read-only call, signed-in landing or push dry-run and recorded privately; Blocked items have a recorded consequence and route-around; no chargeable step proceeds without the money warning | 1 and every phase entry; O1–O15 listed 2026-12-05, none verified |

Use the owner, timing and consequence table above for all open gates. Repeat the
relevant full test/type/lint/build/security suite after configuration/code changes;
for documentation-only updates check factual consistency, links, structure and secrets.
Name unavailable checks and obtain a fresh-context review for nontrivial implementation.

## Data configuration and authority ownership

### Domain groups

This is the **target domain model**, not a list of deployed tables. Current
[models](backend/app/models.py) implement a bounded subset. In particular rooms,
memory items, chunks, schedules and skill/workflow versions remain future; a name
in this list is not evidence of a subsystem.

- Identity: Principal, Workspace, Membership, RoleGrant, Session, Invitation, RecoveryChallenge.
- Collaboration: Room, RoomMembership, Message, Task, TaskDependency.
- Execution: AgentDefinition, ProviderBinding, Runner, RunAttempt, RunEvent, ToolCall, CheckpointReference.
- Authority: CapabilityGrant, Connection, SecretReference, ApprovalRequest, ApprovalDecision, ActionIntent, ActionReceipt.
- Evidence: Artifact, ArtifactVersion, TestEvidence, ReviewEvidence, ReleaseManifest, AuditEvent.
- Knowledge: KnowledgeSource, SourceDocument, DocumentChunk, MemoryItem, DeletionTombstone.
- Operations: WorkflowVersion, SkillVersion, Schedule, UsageLedgerEntry, QuotaReservation, EvaluationCase, BackupManifest.

Every customer-content record needs a workspace ownership path, including joins, search indexes, outbox events, receipts, exports, telemetry references, and blob access. Record the requesting human separately from the executing service principal. Delegation never increases the human's grant.

Approve a canonical tuple containing workspace/task, action type, target, environment, argument hash, artifact/tree hash, policy version, expiry, and approver. Verify it again immediately before the action. Persist intent before an external write; use destination idempotency where supported; retain the destination receipt. An uncertain timeout becomes a reconciliation task, not permission to resend.

Audience checks apply after retrieval and before publication. A readable private source may support a private answer, but not a client-visible room message. Artifact access and live subscriptions are rechecked after revocation. Administrative repair access is explicit and audited; workspace administrator status is not unlimited release authority.

### Single configuration boundary

| Value class | Owner |
|---|---|
| URLs/origins/ports/paths/regions, provider names/models/API versions, timeouts/retries/limits, quotas/retention/resource budgets | Central typed backend/runner settings; validated public frontend configuration generated from approved settings; safe .env.example entries |
| Secrets, keys, credentials, signing material, recovery codes | Approved runtime secret injection plus actual recovery values in ignored CREDENTIALS.md; never frontend bundle, prompts, task rows, build arguments, or logs |
| Branding/copy, prompts, rubrics, skill/workflow templates, reference fixtures, pricing/plan metadata | Versioned validated data/template files; source URL and verification date for changeable provider facts |
| Stable protocol syntax and canonicalization rules | One named protocol module per protocol, tested and documented |
| Public verification keys | Clearly labeled public package/config data; private signing keys remain secrets |

Add regression checks for source-embedded secrets/provider literals and duplicated defaults. Audit tracked/staged/history files and build outputs. Verify environment-variable coverage across typed settings and .env.example. Changing model/provider URL/timeout/reference copy must not require business-code changes. No application implementation can claim configuration hygiene merely because literals were renamed to constants.

## Deployment and recovery procedure for every release

1. Read the private shared infrastructure record without printing credentials. Inventory live resources, Docker projects, actual port bindings, DNS, networks, available memory/disk, and recent utilization. Recorded server size is not free capacity. Reserve unique project resources through the existing ownership record only after checks.
2. Snapshot the exact live files to this project's ignored _live_server/ or memory/deployment/ and compare with local. If live is ahead, reconcile it locally before new work. Never fix primary source on the server.
3. Define an incremental release scope, write tests, choose compatible migrations, and confirm a current encrypted consistent backup/restore path. Builds run locally using pinned inputs; the release contains no credentials or private project records.
4. Produce a release archive, file-hash manifest, image digests, configuration schema/version, migration identifier, SBOM, and rollback instructions. The source revision and deployed tree must be identifiable even when hosted CI is unavailable.
5. Upload a versioned release using the existing unprivileged deployment route. Administrative operations follow the existing host procedure; do not grant general sudo, Docker-group access, or mount the Docker socket into app/agent containers.
6. Bind only the project's assigned loopback web port. Databases, inference, object data, admin endpoints, and workers remain private. Change only the project's Caddy site; preserve the shared Caddy/Docker configuration. Validate before reloading.
7. Deploy migrations with one owner, start health-checked services, then test actual sign-in, role denial, task/approval flow, SSE, uploads, and stage-specific outcomes. Test origin and public TLS, forwarded-header trust, CORS/CSRF/cookies, API/webhook access, and external port exposure.
8. Verify local/live hashes for every touched file and confirm running image digests. Recheck unrelated application health; inspect restarts/OOM, logs, and limits. A successful copy or HTTP 200 alone is insufficient.
9. Deploy approved static cloud bundles through provider-native APIs/CLIs with pinned free SKUs/plan checks. Read back plan association, content manifest/version, HTTPS behavior, and public-data filtering. Do not run automatic cross-cloud failover that provisions services.
10. Retain the previous verified release, recovery manifests, encrypted off-server copies, and authority evidence. Exercise the applicable rollback; never use global prune or down -v. Record parity, real test results, review verdict, observed resource use, and incremental-cost evidence.

Secrets and private metadata in deployment evidence stay in ignored memory/ and CREDENTIALS.md. Public documentation carries scrubbed outcomes only. The shared infrastructure file and my-project-view/ are not changed by this planning task.

### Resource and storage envelope

The deployed release has explicit per-service and job limits owned by typed
deployment/backend configuration; the private release record retains actual
allocation and inventory. The original Phase 1 proposed 4 GiB inference ceiling
was not the deployed allocation and must not be used as capacity evidence. Recheck
live memory/CPU/disk, aggregate database pools, queue limits and impact on existing
applications before any change. Distinguish configured limits, measured consumption,
admission bounds and sustained throughput. If capacity is insufficient, keep new
work blocked or qualify existing isolated hardware; do not consume the whole host.

Avoid permanent duplicate heavyweight environments, on-server frontend compilation,
unbounded model contexts and distributed databases without a justified requirement.
Choose Grafana/Prometheus/Loki/Tempo/OpenTelemetry/Alertmanager or alternatives for
the required observability outcomes, with explicit retention/access/cardinality/cost
bounds. Kubernetes, microservices and Redis can be justified by workload or a stated
learning/capability goal; qualify them in isolated scope before promotion. Bound
logs/events/build archives/model caches/artifact environments/inactive workspaces.
Cleanup preserves personal tests, evidence, persistent volumes and rollback releases.

Baseline off-server backup begins with the first persistent accounts in Phase 2. Use an application-consistent database snapshot plus a coordinated immutable-blob manifest and encrypted configuration recovery. Phase 9 proves the full timed drill; backups are not deferred until then. Backups on the same VPS are insufficient. A private encrypted copy on existing owned storage is the default; the three public static sites must never host backups.

## Missing pieces added and explicit boundaries

| Gap in the original broad scope | Added requirement |
|---|---|
| Account compromise and recovery | Privileged MFA, recovery codes, session revocation, invitation expiry/replay protection, and step-up authorization |
| Uploads and rendering | Quarantine, resource limits, safe extraction, XSS/content-type controls, private storage, and separate artifact view origin |
| Cloud free-tier assumptions | Actual SKU/account verification, no trial dependency, no billing-link automation, quota response, teardown checks, and zero paid inference |
| Shared host safety | Live headroom/network/port inventory, project ownership, per-service limits, unrelated-service checks, and no arbitrary code execution on the VPS |
| Supply chain | Verified dependency registry/license, lockfiles/digests, SBOM, artifact scanning, and no privileged hosted/self-hosted CI for untrusted PRs |
| Schema and restoration | Expand/contract migrations, image/schema compatibility, coordinated blobs/DB backup, timed restoration, deletion tombstones, and backup freshness |
| Audit trust | Separate writable roles, append-only product events, immutable-version references, and off-server signed/digested exports; no claim that a host administrator cannot alter local data |
| Race conditions | Approval version checks, fencing, queue reservations, revocation, cancellation, and uncertain outcomes under concurrent attempts |
| User experience | Mobile review, keyboard/focus/screen-reader flows, reconnect/empty/error/loading states, and honest test/local/live status |
| Portable ownership | Account/service inventory, clean installation, export, restore, runbooks, and operator training without hidden developer credentials |
| Free GitHub limitations | No assumed paid private branch protection; public test test repository only when approved, or explicit manual/local-gateway controls |
| Data lifecycle | Retention, correction, source provenance, sync ownership/conflict policy, deletion through active derivatives and restored backups, and outbound destination disclosure |

Defer arbitrary generated-app hosting, open public signup, untrusted customer-code execution, general visual workflow authoring, A2A federation, n8n embedding, native mobile apps, model training, GPU hosting, dedicated graph databases, and active-active infrastructure. Additional native agent adapters need fresh official authentication/license/usage qualification. No feature is accepted solely because its logo appears in the interface.

## Planning handoff

Start from the **deployed 0.4.0 baseline and the next implementation order above**.
Session start, in this order: project rules, the memory handoff note, the tracker,
then only the phase section in work; verify what they say against source and tests.
First finish the owner actions O1–O5 in one sitting and the Start row, then
close P0 enforcement/loading gaps, then choose the smallest dependency-ready slice;
do not rebuild working features or mark a whole phase closed from partial evidence.
Read project instructions, dossier and memory; define criteria/contracts and current
official versions/pricing before code or resource changes. Coordinate the five
workstreams as appropriate; separate agent delegation requires its own authorization.
Do not implement all ten phases in one unreviewable change.

After each phase, report: owner actions verified/Blocked; tracker and memory updated; acceptance criteria met/total; each G1–G9 result; exact real flow exercised; independent review verdict; deployed target/version; local/live parity; cost/plan evidence; measured limits; and remaining risks. Promote only when that phase's exit gates are met. A skipped optional integration is visibly disabled; a blocked required cloud milestone remains open.

The plan is complete when its ten phases, parallel streams, deployments, cost restrictions, original-case traceability, added scenarios, and release gates are documented and checked. The product becomes a production candidate only after those implementation and operational gates actually pass.
