# Security architecture and threat model

## Implemented controls

Opaque server-side sessions, Argon2 password hashing, secure production cookies, session rotation/revocation, exact Origin and CSRF checks protect API mutations. Workspace membership and role authorization precede protected object access. Private API responses use `Cache-Control: no-store`; public caches must never store account or workspace responses.

Task revisions and artifact hashes bind approvals to exact content. Two distinct authorized accounts approve client and developer decisions. Repository execution requires an operator-created workspace/target/profile grant. Revoked members, sources, grants and stopped workspaces cannot authorize later publication. Agent instructions and retrieved documents never grant permissions.

The web service has no code execution route. Workers use pinned local model digests, structured responses, bounded correction rounds and separate review contexts. Protected test answers remain outside the model and guest. Rootless gVisor uses a read-only minimal rootfs, no guest network, no host credentials, fresh case processes and CPU/memory/process/output/time limits. Candidate output is untrusted data.

## Main threats and responses

| Threat | Control and verification |
|---|---|
| Guessed IDs and tenant crossover | Per-request membership/role checks and outsider denial tests |
| Session theft/CSRF | TLS, HttpOnly/Secure cookies, exact Origin, synchronizer token, revocation |
| Prompt injection or malicious source | Explicit source selection; source text cannot modify permissions or approval gates |
| Generated code escape/resource abuse | Isolated guest, private host boundary, bounded resources and negative probes |
| Stale review or concurrent Git writers | Revision/hash approval, expected-old-ref atomic comparison, native index lock |
| GitHub connector misuse | Fine-grained token for the approved repositories only (Contents and Pull requests), never sent to models, logs or receipts; one review branch per release intent created atomically, target branch never written; reconciliation writes no content (it compares Git blob hashes and may only open the missing pull request); webhooks verified with HMAC-SHA256 before parsing, deduplicated, and limited to branches this service recorded |
| Worker retries and interrupted writes | Leases/fencing, intent ledger, idempotency and uncertain receipt reconciliation |
| Malicious or oversized uploads | Name and type allowlist (no archive, HTML, SVG or executable types); content must match the type; archives hidden inside images or PDFs are rejected; PDFs are screened for scripts and actions, including escaped names and compressed streams, as a best-effort check; bounded image headers; per-file, workspace, total and free-space limits; upload slots only for a valid session token, one per session, with a body deadline; hash-addressed private storage that never follows links; and attachment-only downloads with `nosniff` and a sandboxing CSP. Text files may contain markup but are never rendered by this site (FILE-01/02 tests) |
| Secret/dependency exposure | Ignored environment/recovery stores, public-source scans, pinned dependencies and CI audits |

## Operator requirements

Use least-privilege service accounts and database roles, pinned SSH host keys, private database/inference listeners, maintained TLS, bounded logs, verified encrypted backups and tested restoration. Do not expose Ollama, PostgreSQL, Docker sockets or runner state to the Internet. Keep runtime secrets outside source, browser bundles, logs and command arguments. Restrict operator access using MFA at the access provider where available.

### Two-step sign-in (deployed 2026-12-05)

Users can turn on time-based one-time codes (RFC 6238, six digits, 30-second steps)
from the control interface. Enrollment activates only after a valid code, issues
`SH_MFA_RECOVERY_CODES` (default ten) single-use recovery codes shown once, and ends the user's other sessions. Confirming
setup requires the account password, so a borrowed signed-in session cannot bind an
attacker's authenticator. With it on,
a correct password creates a short pending session that reaches no protected API until
a valid code or unused recovery code completes sign-in; the session token then rotates.
A code is accepted once per step, including under concurrent requests (the account row
is re-read under its lock). Wrong codes and the setup password check draw on the same
per-account budget as password sign-in. Failures are counted while the account row is
locked, so simultaneous guesses cannot pass the cap: after `SH_MFA_MAX_FAILURES`
consecutive failures authenticator codes are refused until a recovery code succeeds.
Repeated lockouts mean someone knows the password; the operator responds with
`reset-mfa` followed by `set-password` (below). "Sign out all sessions" also ends pending sign-ins.
Turning it off requires a current code or recovery code.

Secrets are encrypted at rest with Fernet under a key derived (HKDF-SHA256, dedicated
label) from the session secret; recovery codes are stored as SHA-256 hashes. To rotate
the session secret: update the environment file, run `python -m app.manage
rewrap-mfa-secrets --old-secret-stdin` (previous secret on a protected pipe) while the
API is still stopped, then restart the API. Restarting first makes every enrolled user
fail with `mfa_reenrollment_required` until the rewrap runs. The command is safe to
re-run and reports any secret it cannot read. `SH_MFA_REQUIRED_FOR_OWNERS` (default off) blocks workspace-owner
changes until the owner enrolls; turn it on only after every owner has enrolled. It is on in the hosted production deployment since 2026-12-10.
When both the authenticator and the recovery codes are lost, an operator verifies the
person out of band and runs `python -m app.manage reset-mfa --email USER_EMAIL`. It
turns two-step sign-in off, ends every session of that account and disables the
current password in the same transaction, so a reset cannot hand the account to
whoever already holds the password. The operator then runs `python -m app.manage
set-password --email USER_EMAIL` and gives the new password to the verified person out
of band. `set-password` also ends every session. Neither is self-service.

Signed-in users can list their own sessions (start time and a browser label truncated to 120 characters; the row is deleted when the session ends or expires, and copies remain in encrypted backups until their retention ends) and end any session other than the current one; ending it signs that browser out at its next request.

Application-level authorization is implemented. PostgreSQL row-level security (migration 0004) is a second layer under the application's membership checks: the restricted runtime role sees and writes workspace rows only for workspaces the signed-in user belongs to, using a transaction-local user id that is reset on every pooled connection. The worker, operator commands and the invitation lookup run in an explicit system scope. Limits: RLS guards against a missed application filter, not SQL injection or a compromised system-scope process; the users, sessions and recovery-code tables are account-scoped, not tenant-scoped; and policies do not check that cross-references inside one row point to the same workspace. Permanent source erasure is implemented for workspace owners. Disk/volume encryption, independent penetration testing, supply-chain attestation, erasure of messages/files/whole accounts by self-service and continuous capacity testing require deployment-specific qualification. No scanner result establishes blanket security certification.

## Vulnerability handling

Use the private reporting route in [SECURITY.md](../SECURITY.md). Do not post credentials, personal information or exploit details in public issues. Assess impact, contain/revoke affected access, preserve redacted evidence, patch, verify and publish an appropriate advisory. Keep incident chronology and corrective actions.

References: [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [multi-tenant security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html), [gVisor production guide](https://gvisor.dev/docs/user_guide/production/).

Maintained by [Zahidul Islam](https://github.com/Zahidulislam2222). See the [documentation index](README.md) and [delivery roadmap](roadmap.md).
