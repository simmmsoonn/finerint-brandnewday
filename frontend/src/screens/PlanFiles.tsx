"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { messageOf, upload } from "@/api/client";
import { keys, useDeleteDocument, useDocuments } from "@/api/hooks";
import type { Case, SourceDocument } from "@/api/types";
import { Cross, FileIcon } from "@/components/icons";
import { ErrorNote } from "@/components/Page";
import { checkFile, FILE_ENDINGS, FILE_TYPES, guessType, uploadForm } from "@/lib/files";
import { fileKind, today } from "@/lib/words";
import { Dialog } from "./Dialog";

/** The person's own files. They can be added and removed until the plan is approved. */
export function PlanFiles({ current, open }: { current: Case; open: boolean }) {
  const documents = useDocuments(current.id);
  const remove = useDeleteDocument(current.id);
  const chooser = useRef<HTMLInputElement>(null);
  const [chosen, setChosen] = useState<File[]>([]);
  const files = documents.data?.filter((document) => document.kind === "upload");
  return (
    <section className="panel stack">
      <h2>Your files</h2>
      {files && files.length > 0 && (
        <ul className="frows">
          {files.map((file) => (
            <li key={file.id} className="frow">
              <FileIcon kind={fileKind(file)} />
              <span className="fname">
                {file.title}
                {file.problem && <small className="fproblem">{file.problem.replace(/ \(\w+(?:Error|Exception)\)/, "")}</small>}
              </span>
              {open && (
                <button className="fx" type="button" aria-label={`Remove ${file.title}`} disabled={remove.isPending} onClick={() => remove.mutate(file.id)}>
                  <Cross />
                </button>
              )}
              <span className="fullname" role="tooltip">
                {file.title}
              </span>
            </li>
          ))}
        </ul>
      )}
      {files?.length === 0 && <p className="hint">{open ? "No files yet. The agents will still search public sources." : "No files were added. The agents search public sources."}</p>}
      {open && files?.length === 0 && current.goal !== "startup" && !current.company.cik && (
        <p className="note">
          <b>Add the latest annual report.</b> We found no SEC filings for this company. Without its report, most ratios can&apos;t be calculated.
        </p>
      )}
      {documents.isPending && <p className="hint">Loading…</p>}
      <ErrorNote error={remove.error ?? (documents.data ? null : documents.error)} />
      {open && (
        <>
          <button className="btn" type="button" onClick={() => chooser.current?.click()}>
            Add files
          </button>
          <input
            ref={chooser}
            type="file"
            multiple
            hidden
            accept={FILE_ENDINGS}
            aria-label="Files to add"
            onChange={(event) => {
              setChosen([...(event.target.files ?? [])]);
              event.target.value = ""; // So the same file can be chosen again
            }}
          />
        </>
      )}
      {chosen.length > 0 && <AddFiles current={current} files={chosen} onClose={() => setChosen([])} />}
    </section>
  );
}

type Row = { file: File; type: string; date: string; problem: string | null; share: number | null; done: boolean };

/** What kind of file it is decides how far the agents trust it, so the person says it for each one. */
function AddFiles({ current, files, onClose }: { current: Case; files: File[]; onClose: () => void }) {
  const client = useQueryClient();
  const [rows, setRows] = useState<Row[]>(() => files.map((file) => ({ file, type: guessType(current.goal, file.name), date: "", problem: checkFile(file), share: null, done: false })));
  const [sending, setSending] = useState(false);
  const change = (index: number, part: Partial<Row>) => setRows((now) => now.map((row, at) => (at === index ? { ...row, ...part } : row)));
  const latest = [current.as_of_date, today()].sort()[0]!;
  const left = rows.filter((row) => !row.done && !checkFile(row.file));

  /** One after the other, because the backend reads each file fully before it answers. A file that failed can be tried again. */
  const send = async () => {
    setSending(true);
    let failed = rows.some((row) => checkFile(row.file) !== null);
    for (const [index, row] of rows.entries()) {
      if (row.done || checkFile(row.file)) continue;
      change(index, { share: 0, problem: null });
      try {
        await upload<SourceDocument>(`/api/cases/${current.id}/documents`, uploadForm(row.file, row.type, row.date), (share) => change(index, { share }));
        change(index, { done: true });
      } catch (error) {
        failed = true;
        change(index, { share: null, problem: messageOf(error) });
      }
    }
    await client.invalidateQueries({ queryKey: keys.documents(current.id) });
    setSending(false);
    if (!failed) onClose();
  };

  return (
    <Dialog title={files.length === 1 ? "Add this file" : "Add these files"} onClose={() => sending || onClose()}>
      <form
        className="stack"
        onSubmit={(event) => {
          event.preventDefault();
          void send();
        }}
      >
        <ul className="adds">
          {rows.map((row, index) => (
            <li key={index}>
              <p className="addname">{row.file.name}</p>
              {checkFile(row.file) || row.done ? null : (
                <div className="fields">
                  <label>
                    Type
                    <select className="field" required disabled={sending} value={row.type} onChange={(event) => change(index, { type: event.target.value })}>
                      <option value="">Choose a type</option>
                      {FILE_TYPES[current.goal].map((type) => (
                        <option key={type.value} value={type.value}>
                          {type.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Published on, if you know it
                    <input className="field" type="date" max={latest} disabled={sending} value={row.date} onChange={(event) => change(index, { date: event.target.value })} />
                  </label>
                </div>
              )}
              {row.problem && (
                <p className="note" role="alert">
                  {row.problem}
                </p>
              )}
              <p className="hint" role="status">
                {row.done ? "Added" : row.share === null ? "" : row.share < 1 ? `Sending, ${Math.round(row.share * 100)}%` : "Reading the file…"}
              </p>
            </li>
          ))}
        </ul>
        <div className="row">
          <button className="btn main" type="submit" disabled={sending || !left.length}>
            {sending ? "Adding…" : left.length > 1 ? `Add ${left.length} files` : "Add file"}
          </button>
          <button className="btn" type="button" disabled={sending} onClick={onClose}>
            {rows.some((row) => row.done) ? "Close" : "Cancel"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
