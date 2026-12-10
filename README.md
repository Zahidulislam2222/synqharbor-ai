# SynqHarbor AI

**One workspace. Human-led. Agent-powered.**

A self-hostable collaboration and controlled AI delivery platform maintained by
**[Zahidul Islam](https://github.com/Zahidulislam2222)**.

[Website](https://synqharbor.zahidul-islam.com/) · [Application](https://synqharbor.zahidul-islam.com/control/) · [Documentation](docs/README.md) · [Roadmap](docs/roadmap.md)

![SynqHarbor harbor artwork](public/media/harbor.webp)

## What it does today

Release **0.4.0** (2026-12-10) is deployed on the public site and API. Each item below
is implemented and running in production. Application behavior is covered by automated
tests; the off-host backup copy and restore drill run from the maintainer's workstation.

**Collaboration**

- Authenticated workspaces with owner, developer and client roles, invitations, revocation and workspace stop.
- Tasks with explicit acceptance criteria, revisions and stale-decision protection.
- Conversations: a general channel, named channels, private two-person conversations and one level of threaded replies.
- Mentions with a personal unread list.
- Private workspace files: type/content/size checks on upload, attachment-only downloads, quotas and deletion.
- Live updates over an authorized event stream, with automatic reconnect and a polling fallback.

**Controlled AI delivery**

- Cited drafting from selected source documents, using a pinned local model and a separate Reviewer context.
- Operator-approved Python repository changes, tested in a rootless gVisor sandbox against protected tests.
- Immutable artifact hashes and two distinct human approvals (client and developer) on the exact same version.
- Atomic Git publication at the approved base, with reconciliation after an uncertain interruption.
- GitHub delivery: an approved change becomes a review branch and pull request; signed, deduplicated webhooks report its state. The target branch is never written.
- Schedules: recurring drafts at a local time and weekdays, exactly once per slot. Every result still needs both approvals.

**Security and data protection**

- Argon2 passwords, opaque HttpOnly sessions, exact-origin and CSRF checks on every write.
- TOTP two-step sign-in with QR setup and single-use recovery codes, available to every account and required for workspace owners on the live service, plus a list of signed-in sessions that can be ended.
- PostgreSQL row-level security on all 22 workspace tables, beneath the application's role checks.
- Permanent source erasure for owners: the text is removed from sources and from every run that used them, and erasures are reapplied after any backup restore. Approved results that used an erased source stay in the workspace but can no longer be delivered.
- Nightly encrypted database and file backups that the server itself cannot decrypt, an off-host copy and scheduled isolated restore drills.
- An external uptime check every 15 minutes with email alerts.

A read-only help assistant (public help and signed-in guidance) is built and tested, but it
stays switched off in production until the local model passes its evaluation threshold.
See [help assistant](docs/assistant.md).

`/control/` is the authenticated application with saved records. `/workspace/` is a separate
browser-local interface whose state resets on reload. Account enrollment is operator-managed.
The [implementation inventory](docs/implementation-status.md) lists every capability with its
evidence, and the [readiness record](docs/readiness.md) lists what is verified, unverified or
deferred.

## Status and targets

| Area | Today | Target and next gate |
|---|---|---|
| Availability | Single host, health checks, external uptime check, tested restores | 99% over a rolling 30 days, measured before it is stated as achieved ([reliability](docs/reliability.md)) |
| Scale | One host; a bounded load test (10 requests/s for 60 s) had 0 errors and p95 under 450 ms | 1M+ simultaneous users through staged, measured expansion ([scalability](docs/scalability.md)) |
| Recovery | Nightly encrypted backups, off-host copy, isolated restore drills | Initial objective RPO ≤24h / RTO ≤8h (not yet measured in a real incident); RPO ≤15 min / RTO ≤1h after WAL/PITR and redundancy ([disaster recovery](docs/disaster-recovery.md)) |
| Customer data | Operator-managed accounts only | Legal and contractual review before any customer personal data ([legal readiness](docs/legal-readiness.md)) |

## Run frontend and backend

Use Node.js 24 LTS, Python 3.12 and PostgreSQL. Copy safe settings from
`.env.example` into private environment files. Public-prefixed values are embedded
in the browser; never place credentials there.

```sh
npm ci
npm run dev
python3 -m venv .venv-api
.venv-api/bin/python -m pip install -r backend/requirements.txt
cd backend
../.venv-api/bin/python -m app.database
../.venv-api/bin/python -m app.manage create-user --email USER_EMAIL --name USER_NAME
../.venv-api/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
# Separate supervised process:
../.venv-api/bin/python -m app.worker
```

Local HTTP requires its own non-Secure cookie name and exact configured origin.
Production uses HTTPS and secure host cookies. Configure installed local model
digests and a checksum-qualified runner before enabling execution. See
[self-hosting](docs/self-hosting.md), [core setup](docs/core-engine.md),
[configuration](docs/configuration.md) and [deployment templates](infra/README.md).

## Verify

```sh
npm test
npm run typecheck
npm run lint
npm run build
cd backend
../.venv-api/bin/python -m pip install -r requirements-dev.txt
../.venv-api/bin/python -m pytest -q
../.venv-api/bin/ruff check app runner migrations tests
../.venv-api/bin/mypy app
```

CI runs frontend/backend quality, dependency audits and Gitleaks/Bandit/Semgrep
security checks. Actual model quality, sandbox behavior, production workflows,
restart and encrypted restore require their own environment-specific checks.
Read the [release checklist](docs/release-checklist.md) and [changelog](CHANGELOG.md).
The [readiness record](docs/readiness.md) identifies remaining operating gates,
their consequences and the maintainer responsible for them.

## Public documentation

| Topic | Guide |
|---|---|
| System and boundaries | [Architecture](docs/architecture.md), [API](docs/api.md), [core workflows](docs/core-engine.md) |
| Installation and configuration | [Self-hosting](docs/self-hosting.md), [configuration](docs/configuration.md), [backend](backend/README.md) |
| Security and reporting | [Threat model](docs/security.md), [SECURITY.md](SECURITY.md) |
| Privacy, law and responsible AI | [Privacy](docs/privacy.md), [cookies](docs/cookies.md), [processing](docs/data-processing.md), [legal readiness](docs/legal-readiness.md), [terms](docs/terms.md), [acceptable use](docs/acceptable-use.md) |
| Reliability and recovery | [99% objective](docs/reliability.md), [operations](docs/operations.md), [disaster recovery](docs/disaster-recovery.md) |
| Future 1M+ simultaneous users | [Scale architecture](docs/scalability.md), [performance qualification](docs/performance-testing.md), [cost boundaries](docs/cloud-costs.md) |
| Delivery and accessibility | [Roadmap](docs/roadmap.md), [ten-phase build plan](BUILD-PLAN.md), [accessibility](docs/accessibility.md) |
| Shareable overview | [Technical overview](docs/technical-overview.md), [PDF](public/documents/SynqHarbor-AI-Technical-Overview.pdf) |

The **99% rolling-30-day availability objective** and future **1M+ simultaneous-user
envelope** have documented workload, qualification, operational and funding gates.
Scale is an architectural target; release-specific measurements establish actual
capacity. Applicable legal duties depend on the operator, market, data and use.

## Structure

```text
src/              Next.js routes, React interfaces, public settings and JSON copy
backend/app/      FastAPI, durable worker, sessions, approvals and Git control
backend/runner/   Protected Python harness executed inside gVisor
backend/data/     Maintained prompts, specifications and repository profiles
backend/migrations/ Frozen Alembic migrations
backend/tests/    Automated backend regression suite
tests/            Automated frontend regression suite
docs/             Public engineering, policy and operating documentation
infra/            Portable frontend/backend deployment templates
.github/          Public CI, issue templates and contribution workflow
```

## Ownership, contribution and license

Read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
and [SECURITY.md](SECURITY.md). Community support has no contracted response-time
SLA. Never put confidential data in public issues.

Source is [Apache 2.0](LICENSE). Dependencies, models and fonts retain their own
licenses; see [third-party notices](THIRD-PARTY-NOTICES.md). Credentials, deployment
access details, private recovery records and operator documents are excluded from
public source.
