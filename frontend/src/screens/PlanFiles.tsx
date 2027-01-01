"use client";
import { useRef, useState } from "react";
import { messageOf } from "@/api/client";
import { useDeleteDocument, useDocuments } from "@/api/hooks";
import type { Case } from "@/api/types";
import { Cross, FileIcon } from "@/components/icons";
import { ErrorNote } from "@/components/Page";
import { checkFile, FILE_ENDINGS, FILE_TYPES, guessType } from "@/lib/files";
import { fileKind, today } from "@/lib/words";
import { Dialog } from "./Dialog";
import { usePlanUploads, type Sent } from "./usePlanUploads";

/** The person's own files. They can be added and removed until the plan is approved. */
export function PlanFiles({ current, open, busy }: { current: Case; open: boolean; busy: boolean }) {
  const documents = useDocuments(current.id);
  const remove = useDeleteDocument(current.id);
  const chooser = useRef<HTMLInputElement>(null);
  const [chosen, setChosen] = useState<File[]>([]);
  const uploads = usePlanUploads(current.id);
  const files = documents.data?.filter((document) => document.kind === "upload");
  const none = files?.length === 0 && uploads.waiting.length === 0;
  return (
    <section className="panel stack">
      <h2>Your files</h2>
      {((files && files.length > 0) || uploads.waiting.length > 0) && (
        <ul className="frows">
          {files?.map((file) => (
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
          {uploads.waiting.map(({ key, sent, status, error }) => (
            <li key={`upload-${key}`} className="frow">
              <FileIcon kind={fileKind({ title: sent.file.name, kind: "upload" })} loading={status === "pending"} />
              <span className="fname" role="status">
                {sent.file.name}
                {status === "pending" ? (
                  <span className="sr"> is uploading</span>
                ) : (
                  <small className="fproblem">
                    Not uploaded. {messageOf(error).replace(/\.$/, "")}.{" "}
                    {open && (
                      <button className="linkish" type="button" disabled={busy} onClick={() => uploads.again(key, sent)}>
                        Try again
                      </button>
                    )}
                  </small>
                )}
              </span>
              {status === "error" && (
                <button className="fx" type="button" aria-label={`Remove ${sent.file.name}`} onClick={() => uploads.forget(key)}>
                  <Cross />
                </button>
              )}
              <span className="fullname" role="tooltip">
                {sent.file.name}
              </span>
            </li>
          ))}
        </ul>
      )}
      {none && <p className="hint">{open ? "No files yet. The agents will still search public sources." : "No files were added. The agents search public sources."}</p>}
      {open && none && current.goal !== "startup" && !current.company.cik && (
        <p className="note">
          <b>Add the latest annual report.</b> We found no SEC filings for this company. Without its report, most ratios can&apos;t be calculated.
        </p>
      )}
      {documents.isPending && <p className="hint">Loading…</p>}
      <ErrorNote error={remove.error ?? (documents.data ? null : documents.error)} />
      {open && (
        <>
          <button className="btn" type="button" disabled={busy} onClick={() => chooser.current?.click()}>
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
      {chosen.length > 0 && <AddFiles current={current} files={chosen} onSend={uploads.send} onClose={() => setChosen([])} />}
    </section>
  );
}

type Row = Sent & { problem: string | null };

/** What kind of file it is decides how far the agents trust it, so the person says it for each one. The window closes at once, and the files load in the list. */
function AddFiles({ current, files, onSend, onClose }: { current: Case; files: File[]; onSend: (files: Sent[]) => void; onClose: () => void }) {
  const [rows, setRows] = useState<Row[]>(() => files.map((file) => ({ file, type: guessType(current.goal, file.name), publishedOn: "", problem: checkFile(file) })));
  const change = (index: number, part: Partial<Row>) => setRows((now) => now.map((row, at) => (at === index ? { ...row, ...part } : row)));
  const latest = [current.as_of_date, today()].sort()[0]!;
  const good = rows.filter((row) => !row.problem);

  return (
    <Dialog title={files.length === 1 ? "Add this file" : "Add these files"} onClose={onClose}>
      <form
        className="stack"
        onSubmit={(event) => {
          event.preventDefault();
          onSend(good.map(({ file, type, publishedOn }) => ({ file, type, publishedOn })));
          onClose();
        }}
      >
        <ul className="adds">
          {rows.map((row, index) => (
            <li key={index}>
              <p className="addname">{row.file.name}</p>
              {row.problem ? (
                <p className="note" role="alert">
                  {row.problem}
                </p>
              ) : (
                <div className="fields">
                  <label>
                    Type
                    <select className="field" required value={row.type} onChange={(event) => change(index, { type: event.target.value })}>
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
                    <input className="field" type="date" max={latest} value={row.publishedOn} onChange={(event) => change(index, { publishedOn: event.target.value })} />
                  </label>
                </div>
              )}
            </li>
          ))}
        </ul>
        <div className="row">
          <button className="btn main" type="submit" disabled={!good.length}>
            {good.length > 1 ? `Add ${good.length} files` : "Add file"}
          </button>
          <button className="btn" type="button" onClick={onClose}>
            Cancel
          </button>
        </div>
      </form>
    </Dialog>
  );
}
