# Release scope and readiness

Release 0.4.0 (2026-12-10, listed in the [changelog](../CHANGELOG.md)) is an operator-managed website and bounded AI delivery
application. Qualification uses synthetic tasks, dedicated test accounts and a dedicated
test repository. Account enrollment is closed to public self-service. This release does
not establish customer-scale capacity, a contractual service level or readiness for
regulated data.

The maintainer and operational owner is **Zahidul Islam**. A Verified status means
the named check ran in its stated environment; a Deferred or Unverified requirement
is not a passed check. Release-specific evidence and hosted check results accompany
the [GitHub releases](https://github.com/Zahidulislam2222/synqharbor-ai/releases).
Status as of 2026-12-10.

| Requirement | Status | Evidence or remaining gate |
|---|---|---|
| Automated backend behavior | Verified | 194 cases on SQLite and 199 on dedicated PostgreSQL 18 (row-level security, authorization, stale/duplicate decisions, revocation, worker fencing, erasure, schedules, GitHub connector, uploads); hosted CI runs the same suites |
| Automated frontend behavior | Verified | 30 regression cases, TypeScript, lint and static export; includes the CSRF header on body-less writes |
| Tenant isolation in the database | Verified | Row-level security on all 22 workspace tables, checked live at migration 0012; the runtime role cannot bypass it |
| Two-step sign-in (TOTP, recovery codes) | Verified | Implemented and live; since 2026-12-10 the production setting requires it for workspace owners: an owner without it cannot change anything until enrolled |
| Permanent source erasure | Verified | Live check: a cited run was scrubbed, nothing remained visible and the off-database log gained an owner-only entry; the log is copied nightly and pulled off-host. Replay after a real host-loss restore is Unverified |
| Scheduled drafts | Verified | Live check: a slot fired exactly one draft; DST, overlap, catch-up and failure isolation are covered by automated tests |
| GitHub delivery connector | Verified | Live on the dedicated test repository: review branch and pull request, signed webhook reported the merge; the target branch is never written |
| General project-help assistant | Deferred | Implemented (public help and signed-in guidance) and switched off in production: the local model scored 0.25 on the evaluation tasks against a 0.9 threshold. Enable only after a candidate passes the development and held-out sets |
| Product AI memory | Deferred | Not implemented; needs provenance, expiry, correction, deletion and isolation before enabling |
| Expanded system-design and database-engineering qualification | Unverified | Bounded ledger, migration, concurrency and restore evidence exists; query plans/pools, deadline budgets and operated maintenance remain |
| Dependency and source scanning | Verified | Dependency audits, Gitleaks, Bandit and Semgrep pass on every commit and in CI; they do not certify application security |
| Real deployed model, browser and approved delivery journeys | Verified | Supervised HTTPS draft and coding workflows pass with distinct approvals, five protected tests and exact Git publication. The panels added after 2026-12-05 (conversations, files, schedules, erasure) have API-level live checks but no new signed-in browser run |
| Nightly encrypted backups and restore drills | Verified | Daily archives the host cannot decrypt, an off-host copy and isolated restore drills (latest: 30 tables and 1,156 rows equal, file archive complete). A drill is not host-loss failover |
| Delivered outage alerts | Verified | A free external check every 15 minutes runs from the default branch; on 2026-12-10 a normal run passed and a deliberate-failure run delivered the failure email to the maintainer. Scheduled runs can start late, so it is a coarse alarm, not an availability meter |
| 99% rolling-30-day availability | Unverified | Operating target; no qualified 30-day measurement or contractual SLA |
| Representative load, viral bursts and recovery | Deferred | One bounded load test (10 requests/s for 60 s on public pages and health: 0 errors, p95 under 450 ms) measures this host at that moment; no user/RPS capacity is claimed |
| Correlated request telemetry and dashboards | Deferred | Health checks, service logs and audit/run events exist; aggregate latency/error/saturation views need qualification |
| Host/zone resilience | Deferred | Single-host and single-database failure domain; no high-availability claim |
| Customer-data legal and organizational controls | Deferred | Jurisdiction, vendor, contract and retention assessment (LEGAL-01) is scheduled for later by the owner; required before customer enrollment |
| Container/IaC vulnerability qualification and signed provenance | Unverified | Packages are audited and images pinned; image/IaC reports, SBOMs and signing remain |
| Clean-host recreation and formal compatibility/deprecation matrices | Deferred | A versioned API contract snapshot and tested migrations exist; fresh-host recovery and older-client matrices need separate qualification |
| Kubernetes, microservices and Redis execution | Not applicable | Not selected for this release; multiple processes/containers do not establish microservices |

Zahidul Islam owns deferred operational/security work **before customer enrollment
or unattended operation**, and capacity/redundancy work **before expanding admission
or making corresponding commitments**. Consequences are restricted enrollment,
manual supervision, single-host outage risk and no measured large-scale guarantee.
A future operator must explicitly accept ownership and complete the relevant gates.

The [scalability plan](scalability.md), [performance qualification](performance-testing.md),
[reliability policy](reliability.md), [recovery runbook](disaster-recovery.md),
[operations](operations.md) and [legal readiness](legal-readiness.md) define the
workloads, proposed latency/error/RPO/RTO objectives and evidence required next.
No new paid capacity or automatic cloud migration is authorized by these targets.
