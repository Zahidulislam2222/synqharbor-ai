# Operations and release runbook

## Prepare and deploy

Confirm the target host and available capacity using native inventories. Capture the current live files/configuration, compare with the prior local manifest, and reconcile drift before editing. Build from pinned dependencies with the intended public origin. Run tests, types, lint, dependency/security scans and a fresh-context source review. Render deployment settings centrally; secrets remain in private environment files with restricted permissions.

Create a new versioned release and manifest. Provision only the project-specific service account, database identities/storage, local inference and protected runner within approved existing capacity. Migrate using the dedicated migration role; web/worker environments receive only runtime credentials. Validate reverse-proxy/systemd/container settings before activation. Keep database/inference listeners private and public routes on the single HTTPS origin.

## Activate and validate

Start database/inference, take a consistent encrypted backup, apply migrations, re-run the runtime grant step, then start the API and worker. The grant gives the runtime role read/write/delete on every table and, through default privileges, on tables later migrations create; a migration that adds an append-only table must revoke UPDATE and DELETE on it from the runtime role itself. A release that adds a migration cannot roll back by switching code alone: the earlier release reports `migration_required` against the newer schema, so rollback restores the pre-migration backup with the earlier code. Migration 0004 (tenant row-level security) takes short exclusive locks with a five-second lock timeout, so run it only with the API and worker stopped, as the release procedure does. In an emergency the table-owning migration role can run `ALTER TABLE <table> DISABLE ROW LEVEL SECURITY` on the affected table; record it as an incident and re-enable after the fix. Check API schema readiness and actual model/sandbox qualification separately. Validate secure cookies, CSRF/Origin denial, outsider access denial, job completion, protected tests, distinct approvals and Git receipts through HTTPS. Switch the static release and proxy configuration only after preparation succeeds. Compare every deployed source/static/config byte with its local manifest. Preserve unrelated host services.

## Observe and respond

Monitor HTTPS, eligible errors/latency, pool saturation, queue age, worker liveness, disk/memory, model latency and lease/reconciliation failures. Limit log size, redact credentials/content and define retention. Inspect error-budget burn before risky changes. Record incidents and remediation; public status must not disclose private topology or credentials.

## Scheduled backups

A systemd timer on the host (`infra/backend/backup.timer.template`) takes a daily
`pg_dump` and encrypts it with `infra/backend/backup_archive.py`: a fresh AES-256-GCM
key per archive, wrapped with an RSA-4096 public key. The host holds only the public
key, so the stored archives cannot be read with anything found on the host. Each
archive gets a manifest with its hash, the dump hash and per-table row counts taken in
the same database snapshot as the dump; a dump that fails is never stored. Retention
on the host and off-host is set in the private deployment configuration. The key
holder copies new archives off the host daily, verifies their hashes and runs a
restore drill: the newest archive is decrypted off-host, streamed to a throwaway
container with no network on the host, checked against the manifest's row counts,
and removed with its data volume. During that drill the decrypted dump is briefly on
the host, which already holds the live data. Drills never touch the production database.
Right after the dump, the same run archives the private upload blobs (and recently
deleted ones, which wait two days in a trash folder) as a second encrypted archive, so
every file record in the dump has its content in that run. The drill decrypts it and
checks that each restored file record has content whose hash matches.
The recovery point is up to one day plus the time since the last successful pull;
continuous point-in-time recovery is not configured.

## GitHub connector

The GitHub test target is configured with `SH_GITHUB_TARGETS` plus the secrets
`SH_GITHUB_TOKEN` and `SH_GITHUB_WEBHOOK_SECRET` in the private runtime environment; the
API and worker both need them. A workspace can only use a target after an operator grant
(`python -m app.manage grant-repository --workspace ID --target NAME --profile PROFILE`).
Revoke by deleting the fine-grained token on GitHub and removing the grant; queued
deliveries then fail before any write. Rotate the webhook secret on GitHub and in the
runtime environment together. A delivery left `uncertain` is reconciled without writing repository content: if
its review branch exists with the approved bytes it becomes `succeeded`, otherwise it
stays `uncertain` for an operator to inspect on GitHub. A delivery whose branch was
published but whose pull request could not be opened also stays `uncertain` with error `pull_request_unavailable` (its task is not complete); reconciling it opens the pull request, found by branch first so it is never
duplicated. Reconciliation never writes repository content.

## Rollback

Keep the previous release, proxy/service configuration and encrypted database backup. Stop new admissions and let bounded work finish or cancel/reconcile it. Restore the previous frontend/API configuration and restart only project services. Database migrations are additive but schema compatibility must be checked; never blindly downgrade a database with accepted writes. If restoration is required, document lost-write scope against RPO, restore to an isolated database, verify rows/authorization, then place the newest copy of the erasure log at `SH_ERASURE_LOG` (the nightly backup keeps it beside the archives as `erasures.jsonl` and it is pulled off-host with them; use the newest copy, never one stored with an older archive) and run `python -m app.manage reapply-erasures` with the service's runtime environment, so erasures made after the backup are applied again, then reopen. Record actual RTO and final parity.

Account creation is operator-managed: `python -m app.manage create-user --email USER_EMAIL --name USER_NAME` prompts privately for a password. Use `--password-stdin` only with a protected pipe; never put passwords in arguments/history. Repository grants are operator CLI actions, as are `set-password`, `reset-mfa` and `rewrap-mfa-secrets` (see [security](security.md) for their order of use). See [self-hosting](self-hosting.md) and [disaster recovery](disaster-recovery.md).

Maintained by [Zahidul Islam](https://github.com/Zahidulislam2222). See the [documentation index](README.md) and [delivery roadmap](roadmap.md).
