"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { control } from "@/config/control";
import copy from "@/content/control.json";
import { ApiError, request, uploadFile } from "@/lib/control-api";
import styles from "./control.module.css";

interface StoredFile { id: string; name: string; media_type: string; size: number; sha256: string; uploader: string; mine: boolean }
interface Props {
  base: string;
  csrf: () => string;
  role: string;
  busy: boolean;
  run: (operation: () => Promise<void>) => Promise<void>;
  version: unknown;
}

/** Private workspace files: upload, download as an attachment, delete. */
export function Files({ base, csrf, role, busy, run, version }: Props) {
  const text = copy.files;
  const [files, setFiles] = useState<StoredFile[]>([]);
  const [changed, setChanged] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let current = true;
    request<StoredFile[]>(base + "/files", csrf()).then((list) => { if (current) setFiles(list); })
      .catch(() => { if (current) setFiles([]); });
    return () => { current = false; };
  }, [base, csrf, version, changed]);

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const element = event.currentTarget;
    const file = input.current?.files?.[0];
    if (!file) return;
    void run(async () => {
      if (file.size > control.limits.uploadBytes) throw new ApiError("body_limit", 413);
      await uploadFile(base + "/files", csrf(), file);
      element.reset(); setChanged((value) => value + 1);
    });
  };

  const size = (bytes: number) => bytes < 1024 ? bytes + " B"
    : bytes < 1048576 ? (bytes / 1024).toFixed(1) + " KB" : (bytes / 1048576).toFixed(1) + " MB";
  const canDeleteAny = role === "owner" || role === "developer";

  return (
    <section className={styles.panel} aria-labelledby="files-heading">
      <h2 id="files-heading">{text.heading}</h2>
      <p>{text.note}</p>
      {!files.length && <p>{text.none}</p>}
      <ul aria-label={text.heading}>
        {files.map((file) => <li key={file.id}>
          <a href={control.apiPrefix + base + "/files/" + encodeURIComponent(file.id)} download>{file.name}</a>
          {" "}({size(file.size)}, {file.uploader || text.formerMember})
          {(canDeleteAny || file.mine) && <> <button type="button" disabled={busy}
            aria-label={text.deleteNamed.replace("{name}", file.name)}
            onClick={() => { void run(async () => {
              await request(base + "/files/" + encodeURIComponent(file.id), csrf(), undefined, "DELETE");
              setChanged((value) => value + 1);
            }); }}>{text.delete}</button></>}
        </li>)}
      </ul>
      <form onSubmit={submit}>
        <label>{text.choose}
          <input ref={input} type="file" name="file" required accept={control.uploadAccept} /></label>
        <button disabled={busy}>{text.upload}</button>
      </form>
    </section>
  );
}
