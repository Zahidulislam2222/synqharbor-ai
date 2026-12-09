# Help assistant

A read-only AI help assistant for visitors and signed-in members (contract ASSIST-01).
It is built and shipped switched off; it is enabled only after its held-out evaluation
passes on the production model. While it is off or unreachable, its button is hidden
and the rest of the site works as usual.

## What it answers from

- **Public help:** the versioned public site content (`src/content/pages.json`, the
  same file the website is built from), ranked by keyword overlap. The corpus is
  small, so no search index or vector database is used.
- **Signed-in help:** the asking user's own workspaces and, for the workspace open on
  the control page, its recent tasks and run status. The account rows are read, the
  read transaction ends, and only then is the model called. Rows are read after the user's
  membership is checked and under the database's row-level security.

Nothing else: no other users' data, no private notes, no web browsing, no persistent
memory. The browser keeps up to six earlier turns and sends them with each question;
the server stores neither questions nor answers.

## What it can do

Nothing beyond answering. It cannot create, change, approve or run anything. When an
action would help, it names the existing page or control to use. It identifies itself
as an AI and links the contact page when it cannot help.

## Safeguards

- Runs on the local model route on our host; no question leaves the server.
- Source text and account state are passed to the model as data, not instructions.
- Model output must match a strict schema; cited sources are kept only if they were
  actually provided, so it cannot cite a page it did not see.
- Bounded input (1,000 characters), history (6 turns), retrieved context, answer
  length, a per-visitor and per-user request budget, and one answer at a time on the
  shared model; extra requests are refused rather than queued.
- Signed-out visitors share one budget on top of their own, since they can obtain new
  cookies; signed-in members have their own budget and are not affected by it. Stop in the browser ends the request; the server finishes the
  bounded answer (short token cap and per-read timeout) and discards it.
- `SH_ASSISTANT_ENABLED` is the switch; settings are listed in `.env.example`. A
  missing or invalid knowledge file disables only the assistant. Operators point
  `SH_ASSISTANT_KNOWLEDGE` at the released copy of `src/content/pages.json`; the
  model in `SH_ASSISTANT_MODEL` must have a pinned digest in `SH_MODEL_DIGESTS`.

## API

`GET /assistant` returns `{enabled, contact_path}` without setting a cookie.
`POST /assistant/ask` (session cookie, `Origin` and `X-CSRF-Token` as for other
mutations) takes `{message, history?, workspace_id?}` and returns
`{ai, answer, next_step, escalate, contact_path, sources}`. Errors: 503
`assistant_disabled`, `assistant_busy` or `assistant_unavailable`; 429 `rate_limit`.
