# API contract

The authenticated control plane uses `/api/v1`. Its exact machine-readable contract is `GET /api/v1/openapi.json`. `/api/v1/health` checks database connectivity and migration head; inference and sandbox qualification are separate readiness checks.

## Authentication

1. `GET /auth/session` establishes an anonymous HttpOnly cookie and returns a CSRF token.
2. `POST /auth/login` accepts email/password with `Origin` and `X-CSRF-Token` headers; successful authentication rotates the session. When the account has two-step sign-in on, it instead returns `{"user": null, "mfa_required": true, "csrf": ...}` with a short pending session that no protected route accepts. `POST /auth/mfa/verify` with `code` (six digits) or `recovery_code` completes sign-in and rotates the session again.
3. Preserve the returned CSRF token for subsequent mutations. `POST /auth/logout` revokes the session.
4. `POST /auth/register` is controlled by `SH_REGISTRATION_ENABLED`. The hosted release uses operator-managed account creation.
5. `POST /auth/mfa/enroll` returns a new authenticator key; `POST /auth/mfa/confirm` with a current `code` and the account `password` turns two-step sign-in on and returns single-use recovery codes once; `POST /auth/mfa/disable` with a current code or recovery code turns it off. `GET /auth/session` reports `mfa_required` while a sign-in is pending.

Never store the session cookie in JavaScript, URLs or localStorage. Cross-origin writes and missing/stale CSRF tokens are refused. Passwords are Argon2 hashed. TOTP two-step sign-in is available to every account, and a deployment can require it for workspace owners, as the live service does (see [security](security.md)). Email ownership verification and self-service password recovery are future work; operators create/recover accounts through a private verified process.

## Resources

| Family | Responsibilities |
|---|---|
| `/workspaces`, `/workspaces/{id}/state` | Membership-filtered spaces and saved collaboration state |
| `/invitations/accept`, workspace invitations/members | Expiring role invitations and member revocation |
| Workspace tasks/messages/preferences | Validated collaboration, task revisions and per-account preferences |
| Workspace files | Private uploads (raw body, `?name=`), listing, attachment-only downloads and deletion |
| Workspace rooms and room messages | Channels for every member, private two-person conversations and one level of replies |
| Workspace sources/repositories/execution | Scoped knowledge, operator-granted repository visibility and stop state |
| Task runs, workspace runs | Explicit draft/code submission, bounded durable processing and cancellation |
| Task artifacts and approvals | Immutable version/hash review and distinct actor decisions |
| Workspace deliveries | Authorized delivery intent, receipt, downloaded evidence and interrupted release reconciliation |
| `/integrations/github/webhook` | Signed GitHub `pull_request` events for review branches this service created (no session; HMAC-SHA256) |
| `/capabilities` | Configured inference/execution availability; configuration alone is not a successful job |
| `/contact` | Authenticated, bounded contact record; no outbound email delivery is implied |

Inspect OpenAPI for exact methods, schemas and paths. All writes require session/CSRF validation; object access additionally requires workspace membership and the appropriate role. Repository grants have no self-authorizing HTTP route.

## Limits, errors and compatibility

The v1 wire contract limits names to 80 characters, titles to 100, ordinary text to 4,000, artifacts to 20,000 and criteria to 20. Passwords require 12–128 characters. Settings own body, list, task/source/run quotas and request budgets. Responses use stable error codes, including 401 authentication or a wrong password/code, 403 permission/CSRF, 404 inaccessible objects, 409 stale/conflicting work, 422 invalid input, 423 two-step codes locked after repeated failures, 429 exhausted budget and 503 unavailable readiness. Lists are bounded, not an unbounded historical export API.

Mutations use task revisions and action request keys where supported. Reusing keys cannot create duplicate consequential actions. Following a timeout, inspect the recorded run/delivery before retrying. Breaking wire-contract changes require a new API version and migration notes.

## Source erasure

`POST /workspaces/{id}/sources/{source_id}/erase` (owner only) permanently removes a
source's name, text and hash, and their copies in run inputs and run evidence; it returns
`{"erased": true, "runs_redacted": n}` and repeating it changes nothing. It answers 503
`erasure_unavailable` when the server has no off-database erasure log. Owners list
removed, not yet erased sources (name only, no text) with
`GET /workspaces/{id}/sources/removed`. Approved results that used an
erased source can no longer be delivered (409 `source_permission_revoked`).

## Schedules

`GET/POST /workspaces/{id}/schedules` lists and creates recurring draft runs (owners and
developers create; every member can list). A schedule has `name`, `title`, optional
`description`, at least one acceptance criterion in `criteria`, optional `source_ids`, a
local `hour` and `minute`, `weekdays` (0 is Monday) and an optional IANA `timezone`. When
omitted, the server default (`SH_SCHEDULE_DEFAULT_TIMEZONE`) is resolved and stored at
creation, so a later default change never moves existing schedules. At each due slot the
worker creates one task and one draft run acting for the schedule's creator; results still
need both approvals and nothing is sent outside the workspace. Scheduled runs pass the same
checks as a person's (stopped workspace, removed sources, source size, active-run limit)
and count against the same workspace task and run quotas. Exactly one run is created per
slot (unique request key); a slot is skipped while the schedule's previous run is active;
after downtime only the newest missed slot runs, within `SH_SCHEDULE_CATCH_UP_SECONDS`. On
a DST gap the slot moves to the first valid minute; on a repeated hour it runs once.
`last_outcome` is one of `started`, `missed`, `skipped_overlap`, `skipped_stopped`,
`skipped_source`, `skipped_unavailable`, `skipped_limit`, `skipped_queue`, `duplicate`,
`error` (an unexpected failure: recorded, the schedule moves to its next slot or is
disabled if it has none) or `disabled_permission` (the creator lost the owner or developer
role). `POST .../{schedule_id}/state` with `{"enabled": bool}` pauses or resumes (resuming
never replays the paused period and makes the resuming person the creator; repeating the
current state changes nothing); `DELETE .../{schedule_id}` removes it. `next_run_at` is the
next due instant (epoch seconds); `last_slot` is the last slot handled, or the creation or
resume time before the first one, not necessarily a run.

Maintained by [Zahidul Islam](https://github.com/Zahidulislam2222). See the [documentation index](README.md) and [delivery roadmap](roadmap.md).

## GitHub deliveries

For a GitHub repository target, an approved delivery becomes a review branch
`synqharbor/<release intent id>` with one commit whose parent is the approved base, plus
a pull request against the target branch. The connector never writes the target branch.
The delivery's `destination` is `github_pull_request`; its release `receipt` adds
`repository`, `base_branch`, `branch`, `commit`, `base_commit`, per-file hashes and
`pull_request` (`number`, `url`). A delivery is `succeeded` only once its pull request
exists; if the branch was published but the pull request could not be opened, the release
is `uncertain` (error `pull_request_unavailable`) until reconciliation opens it. `release.review_status` is `open`, `changed` (someone pushed to the
branch after approval), `closed` or `merged` (final), as reported by signed webhooks; it
is `null` until GitHub reports an event.

`POST /integrations/github/webhook` accepts only requests whose `X-Hub-Signature-256`
matches the configured secret (401 otherwise; 404 when no secret is configured). Repeated
`X-GitHub-Delivery` ids are acknowledged once (`{"result": "duplicate"}`). Only events for
the pull request this service opened (same repository head, recorded number) count, and
GitHub's `updated_at` orders them, so a late older event cannot undo a newer state. Bodies
over the general body limit (64 KiB) are refused; a missed event leaves `review_status`
stale until it is redelivered from the repository's webhook settings on GitHub.

## Rooms and threads

`GET/POST /workspaces/{id}/rooms` lists and creates conversations. A channel
(`kind: "channel"`, `name`) is created by an owner or developer and readable by every
member. A direct conversation (`kind: "direct"`, `with_user`) joins exactly two current
members; asking again returns the same conversation. `GET/POST .../rooms/{room}/messages`
reads and writes messages; `?thread={message}` lists replies, and `parent_id` posts one.
Replies go one level deep and stay in their parent's room (otherwise 422).

Any message may name up to ten `mentions` (member ids). Each must be able to see the
message: a current member other than the author, and in a private conversation only the
other participant; otherwise the whole message is rejected with 422.
`GET /workspaces/{id}/mentions` lists the caller's own mentions, unread first, with a
short excerpt. `POST .../mentions/read` marks the listed ones read, or all of them when
`message_ids` is empty. A removed member's mentions are deleted.

A direct conversation is visible only to its two participants. Everyone else gets 404,
the same as for a missing room. Its messages never appear in the workspace overview or
its activity list, and the live update stream carries only the changed resource kind.

## Files

`POST /workspaces/{id}/files?name=report.pdf` with the raw file as the body
(`application/octet-stream`) stores a private file. Allowed types are configured
(by default text, Markdown, CSV, JSON, PDF, PNG and JPEG). The content must match the
type; archives (also hidden inside images or PDFs), HTML, SVG, PDFs with scripts or
actions, and oversized image headers are rejected with 422 `file_rejected`. Limits: 413 `body_limit` per file, 409
`quota_exceeded` per workspace, 409 `name_taken`, 507 `storage_full`, and 503
`upload_busy` when too many uploads are in progress (one per session), 408
`upload_timeout` when the body does not arrive in time. `GET .../files/{file}` always
returns an attachment. Clients may delete their own files; owners and developers any.

## Live workspace updates

`GET /workspaces/{id}/events` is a Server-Sent Events stream for members of the
workspace. Each event is `change` with `{"kind": "<resource table>"}` and an `id`
cursor; it carries no content, so clients refetch through the normal endpoints.
Reconnect with `Last-Event-ID` (browsers do this automatically) to replay what was
missed. Other events: `ready` (connected; its id is the current cursor), `reset`
(the cursor is older than the retained window: refetch everything) and `revoked`
(membership ended: the stream closes). Streams send heartbeats, close after a
maximum age and are limited per user and per server process (429 `stream_limit`).
Events are written by a transactional outbox in the same transaction as the change.
Delivery is at least once for transactions that commit within the rescan window
(30 s by default): each poll also asks for recent events the stream has not sent, so a
transaction that committed after a higher id was sent is still delivered, and a
reconnect may repeat recent signals. Clients treat every signal as "refetch", so
repeats are harmless; the page also polls slowly as a safety net. The stream re-checks
both membership and the login session on every poll.
