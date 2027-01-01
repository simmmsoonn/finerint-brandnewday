"use client";
import { useEffect, useId, useRef, useState } from "react";
import type { Goal } from "@/api/types";
import { Cross, FileIcon } from "@/components/icons";
import { checkFile, FILE_ENDINGS, FILE_TYPES, guessType } from "@/lib/files";
import { fileKind } from "@/lib/words";
import { publishedProblem } from "./form";
import type { Picked } from "./useMakePlan";

type Props = { goal: Goal; files: Picked[]; setFiles: (change: (old: Picked[]) => Picked[]) => void; remove: (item: Picked) => void; asOf: string; today: string; busy: boolean; /** The files are on their way, one after the other. */ sending: boolean; checked: boolean };

export const typeOf = (item: Picked, goal: Goal) => (FILE_TYPES[goal].some((type) => type.value === item.type) ? item.type : "");

export function FilesZone({ goal, files, setFiles, remove, asOf, today, busy, sending, checked }: Props) {
  const chooser = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [refused, setRefused] = useState<string[]>([]);
  const id = useId();

  // A file dropped beside the box would otherwise open in the browser and lose the form
  useEffect(() => {
    const stay = (event: DragEvent) => event.preventDefault();
    window.addEventListener("dragover", stay);
    window.addEventListener("drop", stay);
    return () => {
      window.removeEventListener("dragover", stay);
      window.removeEventListener("drop", stay);
    };
  }, []);

  const add = (chosen: File[]) => {
    const same = (a: File, b: File) => a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;
    const fresh = chosen.filter((file) => !files.some((item) => same(item.file, file)));
    setRefused(fresh.flatMap((file) => (checkFile(file) ? [`${file.name}: ${checkFile(file)}`] : [])));
    const good = fresh.filter((file) => !checkFile(file)).map((file): Picked => ({ key: crypto.randomUUID(), file, type: guessType(goal, file.name), publishedOn: "", state: "new" }));
    if (good.length) setFiles((old) => [...old, ...good]);
  };
  return (
    <section className="zone" aria-labelledby={`${id}-title`}>
      <div className="row">
        <h2 className="grow" id={`${id}-title`}>
          Your files
        </h2>
        <span className="hint">Optional</span>
      </div>
      <div
        className={over ? "drop over" : "drop"}
        onDragOver={() => !busy && setOver(true)}
        onDragLeave={(event) => !event.currentTarget.contains(event.relatedTarget as Node | null) && setOver(false)}
        onDrop={(event) => {
          event.preventDefault();
          setOver(false);
          if (!busy) add([...event.dataTransfer.files]);
        }}
      >
        <span className="grow">
          {goal === "startup" ? "Drop the pitch deck, accounts or financial model here" : goal === "equity" ? "Drop the latest annual and interim reports here" : "Drop annual reports, accounts or a loan application here"}
          <br />
          <small>PDF, Word, Excel or PowerPoint, up to 50 MB each</small>
        </span>
        <button className="btn" type="button" disabled={busy} onClick={() => chooser.current?.click()}>
          Choose files
        </button>
        <input
          ref={chooser}
          type="file"
          multiple
          hidden
          accept={FILE_ENDINGS}
          aria-label="Choose files"
          onChange={(event) => {
            add([...(event.target.files ?? [])]);
            event.target.value = ""; // So the same file can be chosen again after it was removed
          }}
        />
      </div>
      {refused.length > 0 && (
        <div className="note" role="alert">
          {refused.map((line) => (
            <p key={line}>{line}</p>
          ))}
        </div>
      )}
      {files.map((item) => (
        <Row key={item.key} item={item} goal={goal} asOf={asOf} today={today} busy={busy} sending={sending} checked={checked} remove={() => remove(item)} set={(changes) => setFiles((old) => old.map((one) => (one.key === item.key ? { ...one, ...changes } : one)))} />
      ))}
    </section>
  );
}

function Row({ item, goal, asOf, today, busy, sending, checked, set, remove }: { item: Picked; goal: Goal; asOf: string; today: string; busy: boolean; sending: boolean; checked: boolean; set: (changes: Partial<Picked>) => void; remove: () => void }) {
  const id = useId();
  const type = typeOf(item, goal);
  const noType = checked && !type;
  const dateHint = publishedProblem(item.publishedOn, asOf, today);
  const wrongDate = Boolean(dateHint) && (checked || Boolean(item.publishedOn));
  const edited = (changes: Partial<Picked>) => set({ ...changes, state: "new", problem: undefined });
  return (
    <div className="frow pick">
      <span className="fbox">
        <FileIcon kind={fileKind({ title: item.file.name, kind: "upload" })} loading={item.state === "sending" || (sending && item.state === "new")} />
        <span className="fname">{item.file.name}</span>
        <span className="fullname" role="tooltip">
          {item.file.name}
        </span>
      </span>
      <label className="flab">
        What is it?
        <select className="field" value={type} disabled={busy} aria-invalid={noType} aria-describedby={noType ? `${id}-type` : undefined} onChange={(event) => edited({ type: event.target.value })}>
          <option value="" disabled>
            Choose…
          </option>
          {FILE_TYPES[goal].map((one) => (
            <option key={one.value} value={one.value}>
              {one.label}
            </option>
          ))}
        </select>
      </label>
      <label className="flab">
        Published on
        <input className="field" type="date" max={asOf || today} value={item.publishedOn} disabled={busy} required={asOf < today} aria-invalid={wrongDate} aria-describedby={dateHint ? `${id}-date` : undefined} onChange={(event) => edited({ publishedOn: event.target.value })} />
      </label>
      <button className="fx" type="button" aria-label={`Remove ${item.file.name}`} disabled={busy} onClick={remove}>
        <Cross />
      </button>
      {noType && (
        <p className="fsay wrong" id={`${id}-type`} role="alert">
          Say what this file is. It decides how far we trust it.
        </p>
      )}
      {dateHint && (
        <p className={wrongDate ? "fsay wrong" : "fsay"} id={`${id}-date`}>
          {dateHint}
        </p>
      )}
      {item.state === "sending" && (
        <div className="fsay">
          <p role="status">{(item.share ?? 0) < 1 ? `Uploading… ${Math.round((item.share ?? 0) * 100)}%` : "Reading the file…"}</p>
          <div className="bar" aria-hidden>
            <i style={{ width: `${(item.share ?? 0) * 100}%` }} />
          </div>
        </div>
      )}
      {item.state === "saved" && !item.problem && <p className="fsay done">Uploaded</p>}
      {item.problem && (
        <p className="fsay wrong" role="alert">
          {item.problem}
        </p>
      )}
    </div>
  );
}
