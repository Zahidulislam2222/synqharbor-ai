# Changelog

## Unreleased

### 2026-12-11

- Fixed an intermittent live-update test failure: the test database shared one connection between threads, so a finishing read could undo another thread's unsaved write. The tests now use a temporary database file, and a regression test covers the case. Test-only change; the service already uses separate database connections.

## 0.4.0 — 2026-12-10

Collects every change deployed since 0.3.0. Database migrations 0003–0012 are additive;
each schema release took an encrypted backup first.

### 2026-12-10

- Corrected the README, docs and website pages that still called two-step sign-in opt-in; the live service requires it for workspace owners. A test now guards the wording.
- Corrected the homepage answers, which still described the browser-only release; a test now guards them.
- Coding runs: when AI-written code crashes inside the sandbox (for example a missing import), the run now gets a correction round with the error type instead of stopping; real infrastructure failures still stop the run.
- Fixed file deletion from the control page: body-less writes now always carry the CSRF token (regression test added).
- Added an external uptime check every 15 minutes with email alerts on failure.
- The API now waits up to 15 seconds for open live-update connections before a restart.
- Refreshed the public documentation, readiness verdicts and technical overview for this release.
- Added a GitHub delivery connector: an approved delivery for a GitHub target becomes a review branch and a pull request (the target branch is never written); signed, deduplicated webhooks report the review state (migration 0010).
- Added a "Using your workspace" guide page, also used by the help assistant.
- Added permanent source erasure for workspace owners: the text is removed from the source, run inputs and run records, and reapplied after any backup restore (migration 0011).
- Added schedules: recurring draft runs at a local time and weekdays, exactly once per slot, with overlap skipping, bounded catch-up and daylight-saving handling (migration 0012).

### 2026-12-09

- Added PostgreSQL row-level security on every workspace table (migration 0004) beneath the application's membership checks.
- Two-step setup now shows a QR code, keeps the same key when the page reloads, offers an explicit "Make a new key", and no longer clears the account panel when you return to the tab.
- Added the `segno` QR library (pure Python, BSD-3-Clause).
- Added a signed-in session list: see each browser signed in to the account and end any other one (migration 0005 records a start time and a short browser label).
- Added live workspace updates: a transactional outbox (migration 0006, tenant-isolated) and an authorized event stream; the control page refreshes on change and polls only as a fallback.
- Added conversations: channels, private two-person conversations and one level of threaded replies (migration 0007, tenant-isolated).
- Added private workspace files: checked uploads (type, content, size and quota), attachment-only downloads and deletion (migration 0009, tenant-isolated); nightly backups now include file content and the restore drill checks it.
- Added mentions: notify members who can see a message, with an unread list and "mark all as read" (migration 0008, tenant-isolated).
- Added a read-only AI help assistant for visitors and signed-in members (local model, grounded in the public site content and the user's own workspace state). It ships switched off until its evaluation passes.
- Added daily encrypted database archives that the server cannot decrypt, an off-host copy and a scheduled restore drill; production moved to PostgreSQL 18.7.

### 2026-12-05

- Added opt-in TOTP two-step sign-in with single-use recovery codes, lockout after repeated wrong codes, and an optional owner enrollment policy.
- Added operator commands to replace a password, reset two-step sign-in and re-encrypt stored secrets after a session-secret rotation.
- Added additive migration 0003; schema releases now take an encrypted backup first and roll back by restoring it.
- Patched dependency advisories in the frontend toolchain and backend runtime.

## 0.3.0 — 2026-10-18

- Added the authenticated `/control/` application and versioned FastAPI contract.
- Added durable PostgreSQL workflows, scoped sources, separate model review and protected Python execution.
- Added distinct human approvals, operator repository grants, atomic Git delivery and downloadable evidence.
- Added private-session request budgets for reverse-proxy deployments and operator-controlled enrollment.
- Added frontend/backend service templates and expanded setup, security, legal, operations, reliability and future capacity documentation.

## 0.2.0 — 2026-10-16

- Added 23 professional product, company, legal and engineering routes.
- Added shared navigation/footer, canonical metadata, sitemap and robots policy.
- Added point-in-time website reachability checking with failure handling.
- Updated public product language and workspace messages.
- Published security/privacy/legal, reliability/recovery, 1M+ capacity, cost and roadmap documentation.
- Added public quality/security CI and contribution guidance.
- Kept new backend functionality outside the release; workspace state remains browser-tab-local.

## 0.1.0 — 2026-10-16

- Original cinematic landing and interactive workspace screens.
- Generated harbor artwork, optimized self-hosted media and silent local video loop.
- Versioned static deployment, archive restoration and file-parity verification.
