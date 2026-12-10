"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { assistant } from "@/config/assistant";
import copy from "@/content/assistant.json";
import styles from "./assistant.module.css";

interface Source { id: string; title: string; path: string }
interface Reply { answer: string; next_step: string | null; escalate: boolean; contact_path: string; sources: Source[] }
type Turn = { role: "user"; content: string } | { role: "assistant"; content: string; reply: Reply };

class AskError extends Error {
  constructor(public readonly code: string) { super(code); }
}

async function call<T>(path: string, init: RequestInit, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(assistant.requestTimeoutMilliseconds);
  let response: Response;
  try {
    response = await fetch(assistant.apiPrefix + path, {
      ...init, credentials: "same-origin", cache: "no-store",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
  } catch {
    if (signal?.aborted) throw new AskError("stopped");
    throw new AskError("unavailable");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: { code?: string } };
    throw new AskError(body.detail?.code ?? "unavailable");
  }
  return await response.json() as T;
}

function message(code: string): string {
  const errors = copy.errors as Record<string, string>;
  return errors[code] ?? errors.unavailable;
}

/** Floating help assistant. No cookie is set until a question is asked. */
export function Assistant() {
  const [open, setOpen] = useState(false);
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [contact, setContact] = useState("/contact/");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);
  // Bumped by New conversation so a reply or error from the old conversation is dropped.
  const conversation = useRef(0);
  const workspace = useRef<string>("");
  const input = useRef<HTMLTextAreaElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  const headingId = useId();
  const panelId = useId();

  useEffect(() => {
    const listen = (event: Event) => { workspace.current = (event as CustomEvent<string>).detail ?? ""; };
    window.addEventListener(assistant.workspaceEvent, listen);
    return () => window.removeEventListener(assistant.workspaceEvent, listen);
  }, []);

  useEffect(() => {
    // A cookie-free GET: while the assistant is switched off or unreachable the button stays hidden.
    call<{ enabled: boolean; contact_path: string }>(assistant.endpoints.status, {})
      .then((status) => { setEnabled(status.enabled); setContact(status.contact_path); })
      .catch(() => setEnabled(false));
  }, []);

  useEffect(() => { if (open && enabled) input.current?.focus(); }, [open, enabled]);

  const close = useCallback(() => {
    controller.current?.abort();
    setOpen(false);
    toggle.current?.focus();
  }, []);

  useEffect(() => {
    if (!open) return;
    const escape = (event: KeyboardEvent) => { if (event.key === "Escape") close(); };
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [open, close]);

  const restart = () => { conversation.current++; controller.current?.abort(); setTurns([]); setError(""); setDraft(""); input.current?.focus(); };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const question = draft.trim();
    if (!question || busy) return;
    const history = turns.slice(-assistant.limits.history).map((turn) => ({
      role: turn.role, content: turn.content.slice(0, assistant.limits.turn) }));
    setTurns((current) => [...current, { role: "user", content: question }]);
    setDraft(""); setError(""); setBusy(true);
    const abort = new AbortController();
    controller.current = abort;
    const current = conversation.current;
    try {
      const session = await call<{ csrf: string }>(assistant.endpoints.session, {}, abort.signal);
      const reply = await call<Reply>(assistant.endpoints.ask, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": session.csrf },
        body: JSON.stringify({ message: question, history, workspace_id: workspace.current || undefined }),
      }, abort.signal);
      if (current === conversation.current)
        setTurns((existing) => [...existing, { role: "assistant", content: reply.answer, reply }]);
    } catch (reason) {
      if (current !== conversation.current) return;
      const code = reason instanceof AskError ? reason.code : "unavailable";
      setError(code === "stopped" ? copy.stopped : message(code));
    } finally {
      setBusy(false);
      if (controller.current === abort) controller.current = null;
    }
  };

  if (!enabled) return null;
  return (
    <div className={styles.root}>
      {open && (
        <section id={panelId} className={styles.panel} role="dialog" aria-labelledby={headingId}>
          <header className={styles.header}>
            <h2 id={headingId}>{copy.heading}</h2>
            <button type="button" onClick={close} aria-label={copy.close}>×</button>
          </header>
          <p className={styles.note}>{copy.disclosure}</p>
          <>
            <ol className={styles.log} aria-live="polite" aria-relevant="additions">
              {turns.map((turn, index) => (
                <li key={index} className={turn.role === "user" ? styles.user : styles.reply}>
                  <strong>{turn.role === "user" ? copy.you : copy.ai}</strong>
                  <p>{turn.content}</p>
                  {turn.role === "assistant" && <>
                    {turn.reply.next_step && <p><em>{copy.nextStep}:</em> {turn.reply.next_step}</p>}
                    {turn.reply.sources.length > 0 && <p>{copy.sources}:{" "}
                      {turn.reply.sources.map((source, i) => <span key={source.id}>{i > 0 && ", "}
                        <a href={source.path}>{source.title}</a></span>)}</p>}
                    {turn.reply.escalate && <p>{copy.escalate} <a href={turn.reply.contact_path}>{copy.contact}</a></p>}
                  </>}
                </li>
              ))}
            </ol>
            <p className={styles.note} role="status">{busy ? copy.thinking : ""}</p>
            {error && <p className={styles.error} role="alert">{error} <a href={contact}>{copy.contact}</a></p>}
            <form className={styles.form} onSubmit={(event) => { void submit(event); }}>
              <label htmlFor={panelId + "-input"}>{copy.label}</label>
              <textarea id={panelId + "-input"} ref={input} rows={3} maxLength={assistant.limits.message}
                value={draft} onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); }
                }} />
              <div className={styles.actions}>
                {busy ? <button type="button" onClick={() => controller.current?.abort()}>{copy.stop}</button>
                  : <button type="submit" disabled={!draft.trim()}>{copy.send}</button>}
                <button type="button" onClick={restart} disabled={!turns.length && !error}>{copy.restart}</button>
              </div>
              <p className={styles.note}>{copy.privacy}</p>
            </form>
          </>
        </section>
      )}
      <button ref={toggle} type="button" className={styles.toggle} aria-expanded={open} aria-controls={panelId}
        onClick={() => (open ? close() : setOpen(true))}>{open ? copy.close : copy.open}</button>
    </div>
  );
}
