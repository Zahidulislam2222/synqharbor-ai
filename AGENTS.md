# SynqHarbor-AI project instructions

The user's global rules remain authoritative. This file adds project context;
it does not replace, weaken, or duplicate the shared global instruction files.

## Current scope

On 2026-10-18 the owner explicitly authorized safely deploying and publishing the
frontend and backend, updating all relevant public documentation, and pushing to
the existing GitHub repository under Zahidul Islam. The bounded drafting/review
and Python coding/test/approved-Git workflows are implemented locally. Deploy them
on the existing host with isolated project services and verify real release flows.
Document future 1M+ simultaneous users and 99% availability as engineering targets.
Avoid demo, sample and prototype labels in public prose. New charges require the
global money warning and fresh authorization. Check the existing Google Doc only
after production and GitHub verification; updating that Doc/PDF is not inferred.

Use the existing host for the authorized deployment. New service charges are not
part of this release. Verify live drift, capacity and the intended scope first.
Keep private recovery records, infrastructure access information and local memory
out of public files and command output.

## Session start and private records

- Read memory/MEMORY.md, relevant indexed notes, and PROJECT-DOSSIER.md.
- Keep all project memory inside memory/; MEMORY.md is an index only.
- Verify Git ignores CREDENTIALS.md, PROJECT-DOSSIER.md, and memory/ before writing.
- Record actual project secrets only in approved environment/storage and the ignored
  CREDENTIALS.md recovery file. Never print secrets in output or chat.
- Update the dossier after notable decisions, verification, fixes, and milestones.
  Preserve existing incident entries; do not invent evidence or incidents.
- Personal scripts belong in ignored manual-tests/ and must never be deleted.
  Keep the future real automated CI suite tracked in a separate directory.

## Implementation gates

- Research the approach, define acceptance criteria, and identify configuration
  ownership before implementing. Use one central typed settings boundary, safe
  .env.example entries, and validated content files after the stack is selected.
- Keep edit scanning and commit scanning enabled. See README.md for the active
  WSL security commands; .pre-commit-config.yaml owns tool configuration.
- Report tests, types, lint, security scans, build, real-flow verification, and
  fresh-context review separately. A missing gate must be stated explicitly.
- Add escaped defects to DEFECT-LOG.md with the gate that should have caught them.
- After a GitHub remote is added, install and verify the machine security CI
  template; leave paid AI review disabled unless explicitly approved.
- For production work, first capture and compare live files, edit locally, verify,
  deploy only within authorization, then prove file parity.
- Stop and give the global-rule money warning before any chargeable action.
- Keep my-project-view/ locked unless the user explicitly requests this project's
  Google Doc update; then update the same Doc and verify its refreshed local PDF.

## Agent memory

Codex: use this project's memory/ explicitly; never write project memory to a
global agent store. Claude: .claude/settings.local.json points auto memory here
using a path for one operating system only. Since 2026-12-05 it holds the native
Windows path. Before WSL Claude use, switch that ignored setting to the WSL path
for this same memory folder, and back again for Windows; verify it loads each time.
A wrong path silently sends memory outside the project.

## Context documents and phase start

Global Rules 25 and 26 apply. One owner per role; link, never copy.

| Role | Owner |
|---|---|
| Requirements | PROJECT-DOSSIER.md section 2 |
| Architecture | PROJECT-DOSSIER.md section 3; docs/architecture.md is its public derivative |
| Design | src/app/globals.css and src/config/ui.ts hold values; DESIGN.md explains use |
| Memory | memory/, starting at the current-state note linked first in memory/MEMORY.md |
| Rules | This file and CLAUDE.md |
| Tracker | Ignored root TASKS.md; the repository has no issue tracker in use |

- Session start: read this file, the current-state memory note and TASKS.md, then
  only the BUILD-PLAN.md phase section in work. Verify against source and tests.
- BUILD-PLAN.md is the public phase plan, not a second requirements or architecture
  document. Do not grow it; evidence belongs in memory/ and the dossier.
- Before a phase starts, the owner finishes that phase's owner actions from
  BUILD-PLAN.md in one sitting; verify each and record it. Never start a phase
  that will stop for a login, key or decision that could have been found upfront.
- Update TASKS.md as tasks start, finish or block; a finished task links evidence.
- Do not swap the recorded stack, structure or visual style without owner agreement.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->
