# Delivery roadmap

The current release implements the frontend and bounded authenticated drafting/review
and Python coding/test/approved-Git workflows. Production evidence is recorded per
release. Scheduled drafts (results still need both approvals) and a GitHub review-branch
connector are implemented; further connectors, unattended external actions,
customer-data legal readiness and large-scale capacity remain explicit gates.
See [core workflows](core-engine.md) and [release acceptance](release-checklist.md).

The authoritative detailed roadmap is [BUILD-PLAN.md](../BUILD-PLAN.md), reconciled
on 2026-10-18 with deployed 0.3.0 and re-audited on 2026-12-05 against the current
engineering rules. It retains ten phases, five workstreams per phase and
deploy/rollback gates, and now adds an entry checklist to every phase. The original 57
acceptance scenarios plus fifteen enforcement, design, database, memory, operations,
legal, scale, assistant, context-document and owner-action gates make
**72 specified scenarios/gates**.
These are requirements, not a count of passing tests.

| Phase | Implemented portion | Future work before full closure |
|---|---|---|
| 1 Foundation | Website, control API/UI, settings, migrations, CI and deployment | Edit-hook failure/coverage and instruction-loading qualification, full threat/supply-chain evidence, planned clouds |
| 2 Identity | Sessions, passwords, invitations, role/membership checks, revocation, opt-in TOTP two-step sign-in with QR setup and recovery codes, and PostgreSQL tenant row-level security | Owner enrollment policy rollout, self-service account recovery and broader identity qualification |
| 3 Collaboration | Persistent messages/tasks/events, durable worker, fencing/retries/cancellation | Rooms/threads/private conversations, authorized push/replay and full compatibility |
| 4 Artifacts | Immutable versions, authenticated evidence, separate exact approvals and receipts | General upload/blob quarantine/quotas, richer action policy and isolated rendered views |
| 5 Execution | Pinned local AI, separate review and protected gVisor Python tests | Remote runner pairing, held-out quality/performance qualification and broader runtimes |
| 6 Delivery | Operator-granted local Git publication with exact-byte and uncertain-outcome checks | GitHub API/webhooks, isolated artifact destination and customer deployment connectors |
| 7 Knowledge and memory | Selected task-source snapshots/citations; private developer memory exists separately | Assistant/session and selected persistent product-memory controls, ingestion/search, provenance/expiry/correction/deletion/restore and optional evaluated embeddings |
| 8 Business workflows | Shared execution/drafting/review/approval primitives; schedules for recurring drafts | Accountability/content packs, versioned skills and optional qualified MCP |
| 9 Operations | Health/logs/events, manual encrypted off-host archive and isolated restore | Scheduled backups/alerts, telemetry/dashboards, load/failure tests, clean-host recovery and handover |
| 10 Qualification | Scoped operator-managed 0.3.0 release and public documentation | Customer-data legal/contractual gates, broader audit, operated uptime and staged capacity |

Rule 24 adds a project-specific assistant across these same phases. Existing
draft/code agents provide foundations; public help/navigation, signed-in workflow
guidance and separate operator assistance remain Deferred under ASSIST-01. The
[detailed assistant contract](../BUILD-PLAN.md#project-specific-ai-assistant-requirement)
defines approved knowledge, authorized live state/tools, exact action confirmations,
bounded conversation/privacy/cost, truthful human escalation, accessible outage/stop/
reset behavior and held-out quality/adversarial evaluation before release. A chat
widget alone does not fulfill the requirement; no owner exception is assumed.
The [numbered feature inventory](implementation-status.md) checks 40 capabilities
and separately lists ten unimplemented general-assistant requirements. This audit
does not add chatbot code or change the deployed release.

The plan now separates [memory layers and private records](../BUILD-PLAN.md#memory-layers-and-private-project-records),
the [seven system-design obligations](../BUILD-PLAN.md#rule-23-system-design-obligations)
and [twelve database-engineering obligations](../BUILD-PLAN.md#rule-23-database-engineering-obligations).
Private project memory exists; product AI memory and assistant conversation remain
future work. A database ledger is not automatically agent memory, and diagrams or
rule headings do not establish executed design/database qualification.

All full phases remain open. The release's eight verified criteria cover its bounded
scope, not full completion of this table or blanket global-rule compliance. See
[current evidence and limits](readiness.md). Fix enforcement/loading first; complete
identity/operations/legal gates before customer or unattended use; enable remaining
features only after their dependencies and acceptance checks pass. Zahidul Islam
owns open work until an operator explicitly accepts handover. Capacity work precedes
admission increases or service commitments; 1M+ simultaneous sessions and 99% uptime
remain targets without qualified operating evidence.

Every phase coordinates frontend, backend, agent/integration, infrastructure and
quality work. Every phase ships a scoped increment with rollback; exit criteria
are verified in the intended environment before that phase is marked complete.

## Cloud and hybrid delivery direction

Prioritize qualified AWS, GCP and Azure components within verified free allowances,
using the existing host for suitable costly or compute-heavy work. Preserve the
current authorized deployment while cloud account/plan eligibility, native resource
inventories, data boundaries, dependency costs and migration/rollback gates are
assessed. See [cloud roles and cost boundaries](cloud-costs.md). Future distributed
control/inference paths need secure adapters and their own workload qualification;
this roadmap enables no automatic paid fallback.

Use verified shared portfolio hubs and app-prefixed resources unless isolation or
service constraints justify an approved exception. Reconcile Spark-only eligibility
with the actual shared GCP billing state before choosing a destination. No AWS/GCP/
Azure application deployment is established by the current release evidence.

Kubernetes, microservices, Redis and IaC are deliberate capability choices, not a
mandatory stack. Explicit learning goals can justify isolated exercises before
traffic growth; retain actual execution, trade-off, recovery and cost evidence.
