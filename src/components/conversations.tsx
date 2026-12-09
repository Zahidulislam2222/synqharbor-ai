"use client";

import { useEffect, useState, type FormEvent } from "react";
import { control } from "@/config/control";
import copy from "@/content/control.json";
import { ApiError, request } from "@/lib/control-api";
import styles from "./control.module.css";

interface Room { id: string; kind: "channel" | "direct"; name: string; open: boolean; member_id?: string | null }
interface MentionItem {
  message_id: string; room_id: string | null; room_kind: string | null; room_name: string | null;
  parent_id: string | null; author: string; excerpt: string; read: boolean;
}
interface RoomMessage { id: string; name: string; text: string; created_at: number; replies: number }
interface Props {
  base: string;
  csrf: () => string;
  members: { id: string; name: string; role: string }[];
  me: string;
  role: string;
  busy: boolean;
  run: (operation: () => Promise<void>) => Promise<void>;
  // Changes after every workspace refresh, including live change signals.
  version: unknown;
}

/** Channels, private direct conversations and one-level threads for one workspace. */
export function Conversations({ base, csrf, members, me, role, busy, run, version }: Props) {
  const text = copy.rooms;
  const [rooms, setRooms] = useState<Room[]>([]);
  const [room, setRoom] = useState("");
  const [thread, setThread] = useState<RoomMessage | null>(null);
  const [messages, setMessages] = useState<RoomMessage[]>([]);
  // Bumped after creating a room so the list reloads before the next workspace refresh.
  const [created, setCreated] = useState(0);
  const [mentions, setMentions] = useState<MentionItem[]>([]);
  const [marked, setMarked] = useState(0);
  const canCreateChannel = role === "owner" || role === "developer";

  useEffect(() => {
    let current = true;
    request<Room[]>(base + "/rooms", csrf()).then((list) => { if (current) setRooms(list); }).catch(() => undefined);
    return () => { current = false; };
  }, [base, csrf, version, created]);

  useEffect(() => {
    let current = true;
    request<MentionItem[]>(base + "/mentions", csrf()).then((list) => { if (current) setMentions(list); })
      .catch(() => undefined);
    return () => { current = false; };
  }, [base, csrf, version, marked]);

  useEffect(() => {
    if (!room) return;
    let current = true;
    const path = base + "/rooms/" + encodeURIComponent(room) + "/messages"
      + (thread ? "?thread=" + encodeURIComponent(thread.id) : "");
    request<RoomMessage[]>(path, csrf()).then((list) => { if (current) setMessages(list); })
      .catch(() => { if (current) setMessages([]); });
    return () => { current = false; };
  }, [base, csrf, room, thread, version]);

  // Clearing here (not in the effect) avoids showing the previous room while the next loads.
  const choose = (id: string) => { setMessages([]); setRoom(id); setThread(null); };

  const submit = (event: FormEvent<HTMLFormElement>, operation: (form: FormData) => Promise<void>) => {
    event.preventDefault();
    const element = event.currentTarget;
    const form = new FormData(element);
    void run(async () => { await operation(form); element.reset(); });
  };

  const selected = rooms.find((item) => item.id === room);
  const others = members.filter((person) => person.id !== me);
  // Who may be mentioned: everyone else for channels; only the other person in a private conversation.
  const mentionable = selected?.kind === "direct" ? others.filter((person) => person.id === selected.member_id) : others;
  const unread = mentions.filter((item) => !item.read);
  const mentioned = (form: FormData) => {
    const people = form.getAll("mentions").map(String);
    if (people.length > control.limits.mentions) throw new ApiError("too_many_mentions", 422);
    return people;
  };

  return (
    <section className={styles.panel} aria-labelledby="rooms-heading">
      <h2 id="rooms-heading">{text.heading}</h2>
      <h3>{text.mentionsHeading.replace("{count}", String(unread.length))}</h3>
      {!mentions.length && <p>{text.noMentions}</p>}
      <ul aria-label={text.mentionsList}>
        {mentions.map((item) => <li key={item.message_id}>
          {!item.read && <strong>{text.unread} </strong>}{(item.author || text.formerMember) + ": " + item.excerpt}
          {item.room_id && <> <button type="button" onClick={() => {
            choose(item.room_id ?? "");
            // A reply opens its thread; the thread's first message loads with it.
            if (item.parent_id) setThread({ id: item.parent_id, name: "", text: "", created_at: 0, replies: 0 });
          }}>
            {text.openConversation}</button></>}
        </li>)}
      </ul>
      {unread.length > 0 && <button type="button" disabled={busy} onClick={() => { void run(async () => {
        await request(base + "/mentions/read", csrf(), { message_ids: [] }); setMarked((value) => value + 1);
      }); }}>{text.markRead}</button>}
      <label>{text.choose}
        <select value={room} onChange={(event) => choose(event.target.value)}>
          <option value="">{text.none}</option>
          {rooms.map((item) => <option key={item.id} value={item.id}>
            {(item.kind === "direct" ? text.directPrefix : "#") + (item.name || text.formerMember)}</option>)}
        </select>
      </label>
      {selected?.kind === "direct" && <p>{selected.open ? text.privateNote : text.closedNote}</p>}
      {selected && <>
        {thread && <p><button type="button" onClick={() => { setMessages([]); setThread(null); }}>{text.back}</button>
          {thread.text && <>{" "}<strong>{thread.name || text.formerMember}</strong>: {thread.text}</>}</p>}
        <p role="status" className="sr-only">{text.count.replace("{count}", String(messages.length))}</p>
        <ul aria-label={thread ? text.replies : text.messages}>
          {messages.map((item) => <li key={item.id}><strong>{item.name || text.formerMember}</strong>: {item.text}
            {!thread && <> <button type="button" aria-label={(item.replies ? text.openThread.replace("{count}", String(item.replies)) : text.reply)
                + ", " + text.replyTo.replace("{name}", item.name || text.formerMember)}
              onClick={() => { setMessages([]); setThread(item); }}>
              {item.replies ? text.openThread.replace("{count}", String(item.replies)) : text.reply}</button></>}
          </li>)}
        </ul>
        {selected.open && <form onSubmit={(event) => submit(event, async (form) => {
          await request(base + "/rooms/" + encodeURIComponent(room) + "/messages", csrf(),
            { text: form.get("text"), mentions: mentioned(form), ...(thread ? { parent_id: thread.id } : {}) });
        })}>
          <label>{thread ? text.replyLabel : text.messageLabel}
            <textarea name="text" required maxLength={control.limits.text} /></label>
          {mentionable.length > 0 && <fieldset><legend>{text.mention}</legend>
            {mentionable.map((person) => <label key={person.id}>
              <input type="checkbox" name="mentions" value={person.id} /> {person.name}</label>)}
          </fieldset>}
          <button disabled={busy}>{text.send}</button>
        </form>}
      </>}
      {canCreateChannel && <form onSubmit={(event) => submit(event, async (form) => {
        const made = await request<{ id: string }>(base + "/rooms", csrf(), { kind: "channel", name: form.get("name") });
        setCreated((value) => value + 1); choose(made.id);
      })}>
        <label>{text.newChannel}<input name="name" required maxLength={control.limits.name} /></label>
        <button disabled={busy}>{text.create}</button>
      </form>}
      {others.length > 0 && <form onSubmit={(event) => submit(event, async (form) => {
        const made = await request<{ id: string }>(base + "/rooms", csrf(), { kind: "direct", with_user: form.get("person") });
        setCreated((value) => value + 1); choose(made.id);
      })}>
        <label>{text.direct}
          <select name="person" required>{others.map((person) =>
            <option key={person.id} value={person.id}>{person.name}</option>)}</select></label>
        <button disabled={busy}>{text.start}</button>
      </form>}
    </section>
  );
}
