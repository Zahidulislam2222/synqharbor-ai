# Delivery roadmap

Release 0.4.0 (2026-12-10) implements the website, the authenticated collaboration
application and the bounded drafting/review and Python coding/test/approved-Git
workflows, with the additions listed in the [changelog](../CHANGELOG.md). Every phase
below has shipped a deployed increment; no phase is marked fully closed, because each
still has qualification work listed in the right-hand column. See
[readiness](readiness.md) for the verdict on every requirement.

The authoritative detailed roadmap is [BUILD-PLAN.md](../BUILD-PLAN.md). It retains ten
phases, five workstreams per phase, deploy/rollback gates and an entry checklist per
phase. The original 57 acceptance scenarios plus fifteen enforcement, design, database,
memory, operations, legal, scale, assistant, context-document and owner-action gates
make **72 specified scenarios/gates**. These are requirements, not a count of passing tests.

| Phase | Delivered and deployed | Remaining before full closure |
|---|---|---|
| 1 Foundation | Website, control API/UI, typed settings, migrations, CI, security scanning, versioned deployments with parity checks, PostgreSQL 18 | Container/IaC reports, SBOMs and signed provenance; clean-host recreation |
| 2 Identity and tenancy | Sessions, invitations, roles, revocation, TOTP two-step sign-in with QR setup and recovery codes, required for workspace owners, session list, row-level security on all 22 workspace tables | Self-service account recovery and step-up checks for sensitive actions |
| 3 Collaboration | Tasks, messages, channels, private conversations, threads, mentions, live updates with replay | Older-client compatibility matrix |
| 4 Artifacts and files | Immutable versions, exact approvals, receipts, private file uploads with content checks and quotas | Isolated rendered views of artifacts |
| 5 Execution | Pinned local AI, separate review, protected gVisor Python tests, help assistant built and switched off | A model that passes the assistant evaluation; broader runtimes and held-out quality/performance sets |
| 6 Delivery | Local Git publication and GitHub review-branch/pull-request delivery with signed webhooks | Customer deployment connectors |
| 7 Knowledge and data control | Source snapshots and citations; permanent source erasure replayed after restores | Product AI memory with provenance, expiry and correction; search/embeddings only if evaluation justifies them |
| 8 Business workflows | Schedules for recurring drafts, exactly once per slot, with both approvals kept | Content packs, versioned skills and optional qualified MCP |
| 9 Operations | Nightly encrypted backups, off-host copy, restore drills, graceful restarts, external uptime check, bounded load test | Request telemetry and dashboards, host-loss recovery drill, staged capacity tests |
| 10 Qualification | Public security, privacy, legal, reliability, scale and recovery documentation; readiness verdicts | Customer-data legal review, measured 30-day availability, independent audit |

Rule 24 adds a project-specific assistant across these same phases. Existing
draft/code agents provide foundations; public help/navigation and signed-in workflow
guidance are implemented and switched off until evaluation passes; separate operator
assistance remains Deferred under ASSIST-01. The
[detailed assistant contract](../BUILD-PLAN.md#project-specific-ai-assistant-requirement)
defines approved knowledge, authorized live state/tools, exact action confirmations,
bounded conversation/privacy/cost, truthful human escalation, accessible outage/stop/
reset behavior and held-out quality/adversarial evaluation before release. A chat
widget alone does not fulfill the requirement; no owner exception is assumed.
The [numbered feature inventory](implementation-status.md) lists every capability
and the remaining general-assistant requirements.

The plan now separates [memory layers and private records](../BUILD-PLAN.md#memory-layers-and-private-project-records),
the [seven system-design obligations](../BUILD-PLAN.md#rule-23-system-design-obligations)
and [twelve database-engineering obligations](../BUILD-PLAN.md#rule-23-database-engineering-obligations).
Product AI memory remains future work. A database ledger is not automatically agent memory, and diagrams or
rule headings do not establish executed design/database qualification.

Verified criteria cover each release's bounded scope, not full completion of this
table. See [current evidence and limits](readiness.md). Complete identity, operations
and legal gates before customer or unattended use; enable remaining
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
