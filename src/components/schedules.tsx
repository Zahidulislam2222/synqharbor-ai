"use client";

import { useEffect, useState, type FormEvent } from "react";
import { control } from "@/config/control";
import copy from "@/content/control.json";
import { ApiError, request } from "@/lib/control-api";
import styles from "./control.module.css";

interface ScheduleRecord {
  id: string; name: string; title: string; timezone: string | null; hour: number; minute: number;
  weekdays: number[]; enabled: boolean; next_run_at: number; last_outcome: string | null;
}
interface Props {
  base: string;
  csrf: () => string;
  role: string;
  busy: boolean;
  run: (operation: () => Promise<void>) => Promise<void>;
  version: unknown;
}

const two = (value: number) => String(value).padStart(2, "0");

/** Recurring draft runs: each due slot creates one task and one draft that still needs both approvals. */
export function Schedules({ base, csrf, role, busy, run, version }: Props) {
  const text = copy.schedules;
  const outcomes: Record<string, string> = text.outcomes;
  const [items, setItems] = useState<ScheduleRecord[]>([]);
  const [failed, setFailed] = useState(false);
  const [changed, setChanged] = useState(0);
  const canEdit = role === "owner" || role === "developer";

  useEffect(() => {
    let current = true;
    request<ScheduleRecord[]>(base + "/schedules", csrf())
      .then((list) => { if (current) { setItems(list); setFailed(false); } })
      .catch(() => { if (current) { setItems([]); setFailed(true); } });
    return () => { current = false; };
  }, [base, csrf, version, changed]);

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const element = event.currentTarget;
    const form = new FormData(element);
    const [hour, minute] = String(form.get("time") || "09:00").split(":").map(Number);
    const zone = String(form.get("timezone") || "").trim();
    const weekdays = form.getAll("weekdays").map(Number);
    const criteria = String(form.get("criteria") || "").split("\n").map((line) => line.trim()).filter(Boolean);
    void run(async () => {
      if (!weekdays.length) throw new ApiError("schedule_days_required", 422);
      if (!criteria.length) throw new ApiError("acceptance_criteria_required", 422);
      await request(base + "/schedules", csrf(), {
        name: form.get("name"), title: form.get("title"), description: form.get("description") || "",
        criteria, hour, minute, weekdays, ...(zone ? { timezone: zone } : {}),
      });
      element.reset(); setChanged((value) => value + 1);
    });
  };

  const change = (item: ScheduleRecord, operation: "toggle" | "delete") => {
    void run(async () => {
      if (operation === "delete") await request(base + "/schedules/" + item.id, csrf(), undefined, "DELETE");
      else await request(base + "/schedules/" + item.id + "/state", csrf(), { enabled: !item.enabled });
      setChanged((value) => value + 1);
    });
  };

  const nextRun = (item: ScheduleRecord) => {
    const zone = item.timezone ?? undefined;
    const when = new Date(item.next_run_at * 1000);
    try {
      return when.toLocaleString(undefined, { timeZone: zone, dateStyle: "medium", timeStyle: "short" })
        + (zone ? " (" + zone + ")" : "");
    } catch {  // this browser does not know the zone: show the instant in the browser's own zone
      return when.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) + " (" + text.yourTime + ")";
    }
  };

  return (
    <section className={styles.panel} aria-labelledby="schedules-heading">
      <h2 id="schedules-heading">{text.heading}</h2>
      <p>{text.note}</p>
      {failed && <p role="alert">{text.loadFailed}</p>}
      {!failed && !items.length && <p>{text.none}</p>}
      <ul aria-label={text.heading}>
        {items.map((item) => <li key={item.id}>
          <strong>{item.name}</strong>: {item.title} · {two(item.hour)}:{two(item.minute)}{" "}
          {item.weekdays.map((day) => text.days[day]).join(", ")} ({item.timezone || text.defaultZone})
          {" · "}{item.enabled ? text.next + " " + nextRun(item) : text.paused}
          {item.last_outcome && <> · {text.last}: {outcomes[item.last_outcome] ?? item.last_outcome}</>}
          {canEdit && <> <button type="button" disabled={busy} onClick={() => change(item, "toggle")}
            aria-label={(item.enabled ? text.pauseNamed : text.resumeNamed).replace("{name}", item.name)}>
            {item.enabled ? text.pause : text.resume}</button>
            <button type="button" disabled={busy} aria-label={text.deleteNamed.replace("{name}", item.name)}
              onClick={() => change(item, "delete")}>{text.delete}</button></>}
        </li>)}
      </ul>
      {canEdit && <form onSubmit={submit}>
        <label>{text.name}<input name="name" required maxLength={control.limits.name} /></label>
        <label>{text.title}<input name="title" required maxLength={control.limits.title} /></label>
        <label>{text.description}<textarea name="description" maxLength={control.limits.text} /></label>
        <label>{text.criteria}<textarea name="criteria" required maxLength={control.limits.text} /></label>
        <label>{text.time}<input name="time" type="time" required defaultValue="09:00" /></label>
        <fieldset><legend>{text.weekdaysLabel}</legend>
          {text.days.map((day, index) => <label key={day}>
            <input type="checkbox" name="weekdays" value={index} defaultChecked={index < 5} />{day}</label>)}
        </fieldset>
        <label>{text.timezone}<input name="timezone" placeholder={text.defaultZone} maxLength={control.limits.zone} /></label>
        <button disabled={busy}>{text.create}</button>
      </form>}
    </section>
  );
}
