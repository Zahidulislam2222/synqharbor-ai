# Page 1 — Product, ownership and release 0.4.0

SynqHarbor AI is a self-hostable collaboration and controlled AI delivery platform. Clients, developers and operators work in one workspace; bounded AI agents draft and code inside that workspace, and every result needs two distinct human approvals before anything is delivered. The project and its public repository are maintained by Zahidul Islam. Source is licensed under Apache 2.0.

Release 0.4.0 (2026-12-10) is deployed on the public website and API. It collects every change since 0.3.0: tenant row-level security, two-step sign-in with QR setup, a signed-in session list, live updates, conversations and mentions, private file uploads, a GitHub review-branch connector, permanent source erasure, schedules for recurring drafts, nightly encrypted backups with restore drills, graceful restarts and an external uptime check. Database migrations 0003 to 0012 are additive, and each schema release took an encrypted backup first.

Verification for this release: the backend suite ran on SQLite and on PostgreSQL 18 with row-level security; the frontend suite, TypeScript checks, lint and static export passed; Gitleaks, Bandit and Semgrep ran before every commit, and hosted CI also ran dependency audits. New features were checked live over HTTPS, and every deployed source and static file was compared byte for byte with the reviewed local release.

What this release is not: it does not claim measured capacity for large user numbers, a contractual service level, or readiness for regulated customer data. Those are documented targets with named gates. Account enrollment is operator-managed while legal review of customer-data processing is outstanding.

How to read this overview: each page states what is implemented and running today, then the target and the evidence still required. The public repository holds the same material in more detail: architecture, API contract, security, privacy, legal readiness, reliability, scalability, performance testing, disaster recovery, operations, roadmap and a requirement-by-requirement readiness record.

# Page 2 — Workspace and collaboration

The authenticated application at /control/ stores everything in the database. A workspace has three roles. Owners manage members, settings and erasure. Developers create tasks, channels and repository work. Clients review content and give the client approval. Invitations are single-use and expire; removing a member revokes their access immediately.

Tasks carry explicit acceptance criteria and a revision number. Changing a task or its criteria makes earlier approvals stale, so a decision always refers to the exact version a person read.

Conversations: every workspace has a general conversation and named channels. Owners and developers create channels; every member can read and post in them. Any two members can open a private conversation that only those two can see, and it closes if one of them leaves. Replies go one level deep under a message.

Mentions: a message can notify up to ten people who can see it. Each person has their own unread list and can mark mentions as read.

Files: members upload private files (text, Markdown, CSV, JSON, PDF, PNG and JPEG, up to 10 MB each). Uploads are rejected when the content does not match the type, hides an archive, or, for PDFs, contains scripts or actions (best-effort screening). Files are stored outside the web root, always download as attachments, count against a workspace quota and can be deleted; deleted content is removed within about three days.

Live updates: the control page receives changes over an authorized event stream backed by a transactional outbox. Membership is re-checked while the stream is open, missed events replay from a cursor, and the page falls back to polling when the stream drops.

Schedules: a recurring draft runs at a chosen local time and weekdays, in a validated IANA time zone, with correct daylight-saving handling. Each time slot produces at most one draft, overlapping runs are skipped and missed slots are caught up only within a bounded window. A scheduled draft faces the same quotas and permission checks as one started by a person, and its result still needs both approvals.

The separate /workspace/ interface is browser-local: its state stays in the current tab and resets on reload.

# Page 3 — System architecture and boundaries

The system has five parts on one existing host, each isolated as its own project service with dedicated users, storage, private listeners and resource limits.

1. A static Next.js frontend, served over HTTPS behind Cloudflare.
2. A same-origin FastAPI control plane at /api/v1. It never executes submitted code.
3. PostgreSQL 18, the single source of truth for accounts, workspaces, tasks, runs, artifacts, approvals, audit events, delivery intents and receipts.
4. A separately supervised worker that claims runs with leases and fencing, calls the local model outside database transactions and starts protected test execution.
5. Local model inference and rootless gVisor sandboxes, reachable only from the host.

Durability: run claims, attempts and leases live in the database, so work survives restarts. Fencing tokens and revision checks stop a stale worker from publishing after another has taken over. Workspace stop, member and source revocation, and repository grant changes take the same database lock as publication, so a change either lands before a new Git write and blocks it, or waits for the bounded in-flight operation to finish.

Events: writes that should notify browsers add an outbox row in the same transaction. The event stream reads that outbox under row-level security, so events reach only members of that workspace. An event carries only a resource kind and a cursor, never content: members can see that some activity happened, including in a private conversation, but not what.

Contract: the exact machine-readable API is published at /api/v1/openapi.json, and a snapshot is enforced in tests so an accidental breaking change fails the build. Breaking changes require a new API version. /api/v1/health checks database connectivity and the migration head; model and sandbox readiness are checked separately.

Isolation on shared infrastructure: the project runs beside unrelated services on the same host without sharing their users, databases or listeners. Deployment releases are versioned directories with a manifest, so the previous release stays available for rollback.

Deliberate non-choices: Kubernetes, microservices and Redis are not selected for this release. Multiple processes on one host do not make this a microservice system, and the documentation does not claim otherwise. These remain options to be justified by measured need.

# Page 4 — Identity, sessions and tenant isolation

Accounts use Argon2 password hashing and passwords of 12 to 128 characters. Sessions are opaque server-side records referenced by an HttpOnly cookie: in production it is Secure, SameSite=Lax and host-prefixed. Sign-in rotates the session, sign-out revokes it and the default lifetime is 24 hours. JavaScript cannot read the cookie, and it never appears in URLs or browser storage.

Every write must come from the exact configured origin and carry a valid CSRF token, including writes with no request body. Private responses are marked no-store so shared caches never keep account or workspace data. A per-session request budget limits abuse behind the reverse proxy.

Two-step sign-in: any account can turn on TOTP. Setup asks for the password, shows a QR code (or a typed key) and confirms a six-digit code before saving. Ten single-use recovery codes are shown once. After ten consecutive wrong codes, authenticator codes are refused until a recovery code succeeds or the operator resets two-step sign-in. Secrets are stored encrypted and can be re-encrypted after a key rotation. Production requires two-step sign-in for workspace owners: an owner who has not enrolled cannot change anything until they do.

Session list: each person can see every browser signed in to their account, with a start time and a short browser label, and end any other session.

Authorization: workspace membership and role are checked before every protected read or write. Objects outside a person's workspaces return the same response as objects that do not exist.

Row-level security: PostgreSQL row policies cover all 22 workspace tables as a second layer beneath the application's checks. The restricted runtime role sees and writes rows only for workspaces the signed-in person belongs to, through a transaction-local identity that is reset on every pooled connection. The runtime role cannot bypass these policies, create schema objects or own tables; migrations use a separate role. The worker and operator commands run in an explicit, audited system scope.

Limits stated plainly: row-level security guards against a missed application filter, not against SQL injection or a compromised system-scope process. Account, session and recovery-code tables are scoped to the account rather than to a workspace.

# Page 5 — AI agents, review and human authority

Two bounded workflows are implemented and running:

1. Drafting: a task, selected source documents and acceptance criteria produce a cited draft from a pinned local model. A separate Reviewer context checks it against the criteria. The client approves the content, then a developer independently approves the release, and the delivery is recorded.
2. Coding: within an operator-granted Python repository scope, the model proposes a multi-file change, protected tests run in an isolated sandbox, a separate review follows, both humans approve, and the exact approved bytes are committed.

Authority stays with people. Agent instructions, retrieved documents and model output never grant permissions. Repository execution needs an operator-created grant tying a workspace, a target and a test profile together; there is no HTTP route that lets a workspace grant itself access. Approvals bind to an exact artifact hash and task revision, and the same person cannot give both approvals.

Model handling: model versions are pinned by digest. Responses must match a structured format, with a bounded number of correction rounds. Model calls run outside database transactions, so a slow model cannot hold locks. Source citations are checked against the documents actually selected.

Source documents are immutable snapshots with content hashes. Revoking a source stops it being used by later runs. Owners can also erase a source permanently: its name, text and hash are removed from the source, from the inputs of every run that used it, and from those runs' drafts, summaries and review notes. Approved results that relied on it stay in the workspace but can no longer be delivered.

Help assistant: a read-only assistant for public help and signed-in guidance is built, with AI disclosure, stop and reset controls, keyboard support, rate and size limits and a contact route when it cannot answer. It runs on the local model and stores no conversation on the server. It is switched off in production because the local model scored 0.25 on the evaluation tasks against a required 0.9. It will be enabled only after a model passes both the development set and the frozen held-out set.

No paid or cloud inference endpoint receives workspace content in this release.

# Page 6 — Protected code execution and delivery

The web process has no code execution route. Candidate code runs only through the worker, inside rootless gVisor with a read-only minimal root filesystem, no guest network, no host credentials, a fresh process per test case, and limits on CPU, memory, process count, output size and time. Protected test answers stay outside both the model and the sandbox, so a candidate cannot read the expected results.

The runner checks the entry point and the import graph of the candidate, so a change cannot satisfy tests by importing a cached or shadowed module instead of its own code. Package-relative imports are supported and tested inside the real sandbox.

Git delivery: preparation happens in an isolated clone with the repository's commit hooks installed. Publication compares the expected branch head atomically and uses Git's own index lock, so it cannot overwrite work that arrived after approval. If the process is interrupted after the commit may have been accepted, the result is recorded as uncertain and the task stays reserved until a read-only reconciliation proves what happened. It is never blindly retried.

GitHub delivery: for an operator-granted GitHub target, an approved change becomes a new review branch and a pull request; the target branch itself is never written. The connector uses a fine-grained token limited to the approved repositories and to contents and pull requests. The token is never sent to models, logs or receipts. GitHub webhooks are verified by signature and de-duplicated by delivery id, then update the recorded review state.

Delivery reports: each delivery produces a downloadable report linking the task revision, artifact hash, approvals, test results and receipt.

Not included: general shell access, arbitrary languages or build systems, automatic deployment to customer infrastructure, and unattended external actions. Each would need its own threat review, permissions model and acceptance tests before it could be added.

# Page 7 — Security controls and vulnerability response

Controls in place: least-privilege service accounts and database roles; private database and inference listeners; no exposure of PostgreSQL, the model server, container sockets or runner state to the Internet; maintained TLS; bounded and redacted logs; runtime secrets kept outside source, browser bundles, logs and command arguments.

Main threats and responses:
- Stolen or replayed sessions: HttpOnly host-prefixed cookies, rotation at sign-in, revocation, a visible session list and two-step sign-in, which the live service requires for workspace owners.
- Cross-site requests: exact origin checks and CSRF tokens on every write.
- Cross-tenant access: role checks on every request plus database row-level security.
- Prompt injection through documents or messages: model output is treated as untrusted data and never grants permissions; humans approve exact content.
- Malicious code from a model: sandboxed execution with no network or credentials, and protected tests the candidate cannot read.
- Malicious uploads: type allowlist, content checks, archive and PDF action rejection, quotas and attachment-only downloads.
- Connector misuse: narrowly scoped token, signed webhooks, never writing the target branch.
- Lost or stale decisions: revision and hash binding, idempotency keys and stale-approval rejection.

Supply chain: dependencies are pinned. Gitleaks secret scanning, Bandit and Semgrep run locally before every commit and again in hosted CI, which also runs dependency audits. These scans reduce risk; they do not certify the application as secure.

Not yet done: independent penetration testing, container and infrastructure vulnerability reports with SBOMs, signed build provenance and qualified disk encryption. They are listed as open items in the readiness record.

Reporting a vulnerability: use the private route in SECURITY.md, never a public issue. Reports are assessed for impact, affected access is contained or revoked, redacted evidence is preserved, a fix is verified and an advisory is published where appropriate.

References: OWASP Session Management and Multi-Tenant Security cheat sheets; gVisor production guidance.

# Page 8 — Privacy, data control and legal readiness

What is processed: account name, email, password hash and sessions; memberships, tasks, messages, mentions and conversation records; selected source documents and run artifacts; uploaded files; schedules; approval, audit and delivery receipts; erasure records; and technical request metadata for security and diagnostics. Help-assistant questions are answered on the host and not stored.

Where it goes: the application database and file storage on the operator's host. The local model receives selected task context on that same host; no paid or cloud AI service receives it. When an operator has granted a GitHub target and both approvals are recorded, the approved change is sent to GitHub. The hosted website uses its existing hosting provider and Cloudflare for delivery and security. There are no advertising or behavioral analytics trackers.

Data control: owners can permanently erase a knowledge source, including its copies inside run records. Each erasure is logged outside the database, copied with the nightly backup, and replayed after any restore before the service reopens. Encrypted backups keep erased text until they expire. Deleted files are removed within about three days; encrypted backup copies remain until backup retention expires. Erasure of messages, uploaded files and whole accounts on request is an operator procedure, not yet self-service.

Rights: requests for access, correction, export or deletion go through a private channel to the maintainer. The requester is verified before any data is disclosed.

Legal readiness: the documentation maps the assessments an operator must complete before accepting customer personal data. In the EU and EEA, that means GDPR controller and processor roles, lawful basis, minimization, retention, processor agreements, international transfers, incident duties and whether a DPIA is needed, plus the EU AI Act's provider and deployer duties. In the United States, it covers FTC consumer-protection duties, state privacy and breach laws, children's data where relevant, and HIPAA only for covered processing of health information. A formal legal review of this deployment is scheduled before any customer data is accepted.

This page describes applicability and controls; it is not legal advice and does not certify compliance.

Official sources: EDPB guidance for small businesses; European Commission AI Act guidance; FTC data protection guidance; HHS cloud computing guidance.

# Page 9 — Reliability and the 99% objective

Target: 99% availability over a rolling 30-day window. That allows 7 hours 12 minutes of unavailable time in 30 days. It is an operating target, not a contractual SLA; a contract would need explicit terms and remedies.

How it is measured: the website, the authenticated API and background work are measured separately. Availability is good eligible events divided by all eligible events, or good probe intervals divided by all scheduled intervals; the two are never mixed. Timeouts, server errors and legitimate in-limit rejections count as failures. Planned maintenance counts against the objective. Gaps in monitoring are reported as unknown, never assumed to be uptime.

In place today:
- An external check, run by a scheduled GitHub Actions job every 15 minutes, requests the website and /api/v1/health with retries and GitHub emails the maintainer when a run fails.
- The health endpoint checks database connectivity and the migration head.
- Services restart automatically, and the API waits up to 15 seconds for open live connections before stopping; live connections still open after that are closed and reconnect automatically.
- Nightly encrypted backups and scheduled restore drills.

Error budget policy: review the rolling window at least weekly. Alert on sustained outage and on fast or slow budget burn. When the budget is exhausted, reliability work comes first, risky releases pause, and recovery evidence is required before normal changes resume. Every incident records detection, impact, mitigation, restoration and corrective actions.

Known limits: the current architecture has one host and one database, so a host failure is an outage until restoration. Recovery objectives today are RPO of 24 hours or less and RTO of 8 hours or less. A full 30-day availability figure has not yet been measured, so 99% is stated as a target only.

Next stage: a multi-zone 99.9% objective (43 minutes 12 seconds per 30 days) with tested failover, redundant dependencies and funded operations, entered only after the 99% objective is met in measurement.

References: Google SRE workbook, implementing SLOs and error-budget policy.

# Page 10 — Scaling toward 1M+ simultaneous users

Target: an architecture that can serve more than one million simultaneously connected users. Connected users, active users, API requests and running AI jobs use different resources, so each is planned separately.

Planning envelope:
- 1,000,000 connected sessions, 10% actively interacting.
- 0.2 requests per second per active user: 20,000 requests per second sustained, and a 40,000 per second burst to qualify.
- Interactive latency target: p95 at or below 500 ms and p99 at or below 1,500 ms, with an error ratio at or below 1%.
- AI work as a separate budget: if 1% of users submit one job per hour, about 2.8 jobs per second arrive; at a 180-second mean duration that is about 500 concurrent jobs.

Baseline today: one host. A bounded load test of 10 requests per second for 60 seconds against public pages and health returned 0 errors, with p95 between 357 and 441 ms. That measures this host at that moment; it is not a user capacity figure.

Stages, each entered only after the previous one meets its latency, error, correctness and recovery criteria:
- 500 to 1,000 users: measure the real active fraction; bounded pools, admission control, queue age and restore drills.
- 10,000: stateless API replicas, shared durable state, connection pooling, indexed queries, tenant quotas and a dedicated event gateway.
- 100,000: regional cells, tenant-aware routing, object storage for large files, caching of public material only, fan-out budgets.
- 1,000,000+: multiple qualified cells and regions, residency routing, hot-tenant isolation, failover and reconnect-storm drills, and distributed load tests at the chosen mix.

Already built for growth: per-tenant quotas, bounded active runs, queue admission before model work, an outbox-based event stream with replay and per-user connection limits, a bounded database pool and tenant isolation in the database itself.

AI capacity: size inference from measured tokens per second, context and output length, model memory and the review multiplier. No GPU count or monthly price is claimed without that measurement. Moving beyond local inference needs a separately reviewed adapter, data-processing agreements and preserved approval boundaries.

Cost control: autoscaling needs an approved maximum. Budget alerts are not spending caps. Large load tests need their own approved environment and budget.

# Page 11 — Operations, backups and recovery

Release process: local code is the source of truth. Before each change the live files are captured and compared with the last release manifest; if anything drifted, it is reconciled locally first. Changes are built from pinned dependencies, tested, scanned and reviewed, then deployed as a new versioned release. After deployment, every source, static and configuration file is compared byte for byte with the reviewed local release, and the real user flows are exercised over HTTPS. A successful HTTP response alone is not accepted as proof.

Database changes: migrations are additive and run with a dedicated migration role. Every schema release takes an encrypted backup first, and rollback means restoring that backup rather than blindly downgrading a database that has accepted writes.

Backups:
- A nightly logical PostgreSQL dump, plus workspace files, encrypted on the host with a public key. The host cannot decrypt its own archives.
- The erasure log is copied with each archive so erasures can be replayed after a restore.
- A daily pull copies the archives off the host to storage under the maintainer's control; the decryption key never sits on the host.
- A scheduled restore drill restores the newest archive into a throwaway, network-isolated database and compares every table's row count with the archive manifest. The latest drill matched 30 tables and 1,156 rows and found the file archive complete.

Restore procedure: stop admissions and declare the recovery point; restore into a new isolated database with separate roles; verify schema, row counts and hashes; check sessions, tenant isolation, sources, artifacts, approvals and receipts; replay the erasure log; inspect any uncertain external actions; then restart services, exercise both workflows over HTTPS, and record the achieved RPO and RTO.

Monitored today: the health endpoint and the external uptime check. Disk, memory, queue age, worker liveness and reconciliation failures are checked by the operator at release time. Logs are size-bounded and redacted. Automated metrics, aggregated latency and error dashboards are the next operations step.

Not yet demonstrated: recovery onto a completely new host after total host loss. Restore drills prove the data can be restored, not that a whole replacement environment can be stood up within the RTO. That drill is on the roadmap.

# Page 12 — Roadmap, licensing and next gates

The ten-phase build plan delivers in vertical increments. Every phase coordinates frontend, backend, agent and integration, infrastructure and quality work, and ships with a rollback path. Every phase has a deployed increment; none is marked fully closed while qualification work remains.

1. Foundation: delivered: website, API, CI, scanning and versioned deployments. Next: container and IaC reports, SBOMs, signed provenance and clean-host recreation.
2. Identity and tenancy: delivered: two-step sign-in (required for owners), session list and row-level security. Next: self-service recovery.
3. Collaboration: delivered: conversations, threads, mentions and live updates. Next: an older-client compatibility matrix.
4. Artifacts and files: delivered: exact approvals and checked private uploads. Next: isolated rendered artifact views.
5. Execution: delivered: local AI, separate review, sandboxed tests and the help assistant, which is switched off. Next: a model that passes the assistant evaluation.
6. Delivery: delivered: Git and GitHub pull-request delivery. Next: customer deployment connectors.
7. Knowledge and data control: delivered: citations and permanent erasure. Next: product memory with provenance, expiry and correction.
8. Business workflows: delivered: schedules. Next: content packs, versioned skills and optional MCP.
9. Operations: delivered: backups, restore drills, graceful restarts and the uptime check. Next: telemetry dashboards, a host-loss drill and staged load tests.
10. Qualification: delivered: public documentation and readiness verdicts. Next: customer-data legal review, measured 30-day availability and an independent audit.

Cloud direction: use AWS, GCP and Azure components within verified free allowances where they fit, and keep heavy local inference and protected execution on the existing host. Any paid growth requires a separate, explicit cost decision; targets in this document are not spending approval.

Licensing: source code is Apache 2.0. Dependencies, model weights, fonts and artwork keep their own licenses, listed in the third-party notices.

Ownership: Zahidul Islam maintains the project and owns all open work until an operator explicitly accepts handover. The readiness record in the repository lists every requirement as Verified, Unverified, Deferred or Not applicable, with its evidence and consequence.
