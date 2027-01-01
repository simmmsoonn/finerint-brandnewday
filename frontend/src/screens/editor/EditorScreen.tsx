"use client";
import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useRef, useState, type CSSProperties } from "react";
import { ApiError, download, messageOf } from "@/api/client";
import { keys, useCase, useChooseDesign, useDesigns, useReportDocument, useRestoreDocument } from "@/api/hooks";
import type { Case, Design, ReportDocument } from "@/api/types";
import { Confirm } from "@/components/Confirm";
import { Loading, Problem } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { casePath, GOAL_NAMES, shortName } from "@/lib/words";
import "@/styles/editor.css";
import { Outline } from "./Outline";
import { SheetPage } from "./SheetPage";
import { Toolbar } from "./Toolbar";
import { useAutosave, type SaveState } from "./useAutosave";

/** The report as sheets of paper that a person can edit. The agents' own report is never changed. */
export function EditorScreen({ id }: { id: string }) {
  const current = useCase(id);
  const report = useReportDocument(id);
  const notReady = (current.data && current.data.stage !== "finished") || (report.error instanceof ApiError && report.error.status === 409);
  const failed = current.error ?? (notReady ? null : report.error);
  if (current.data && report.data && !notReady)
    return (
      <Shell page="editor" current={current.data} step="report" className="edapp" bare>
        <Editor current={current.data} data={report.data} />
      </Shell>
    );
  return (
    <Shell page="editor" current={current.data} step={current.data && "report"}>
      {current.data && notReady ? (
        <main className="home stack">
          <h1>The report isn&apos;t finished yet</h1>
          <p>You can view and edit it as soon as the research is done.</p>
          <div className="row">
            <Link className="btn main" href={casePath(current.data)}>
              Back to the case
            </Link>
          </div>
        </main>
      ) : failed ? (
        <Problem error={failed} retry={() => void (current.error ? current.refetch() : report.refetch())} />
      ) : (
        <Loading words="Opening the report…" />
      )}
    </Shell>
  );
}

/** What stands under the title. */
function statusWords({ step, words }: SaveState, edited: boolean): string {
  if (step === "saving") return "Saving…";
  if (step === "retrying") return `Couldn't save. ${words ?? "Trying again…"}`;
  if (step === "refused") return `Couldn't save. ${words}`;
  if (step === "outdated") return "Your last changes aren't saved";
  return edited ? "Your version. All changes saved" : "Original version, written by the agents";
}

const SANS = "var(--font-sans),system-ui,sans-serif";
const SERIF = "var(--font-serif),Georgia,serif";
/** A design as CSS variables. The house style keeps the fonts of the approved page. */
const lookOf = (design: Design | undefined) =>
  (design ? { "--d-ink": design.ink, "--d-accent": design.accent, "--d-dark": design.dark, "--d-shade": design.shade, "--d-page": design.page, ...(design.photo && { "--d-head": design.serif_head ? SERIF : SANS, "--d-body": design.serif_body ? SERIF : SANS }) } : {}) as CSSProperties;

const EDITED = "AI-generated report, edited by a person. Edits were not checked against the sources.";

function Editor({ current, data }: { current: Case; data: ReportDocument }) {
  const { id } = current;
  const client = useQueryClient();
  const router = useRouter();
  const restore = useRestoreDocument(id);
  const designs = useDesigns();
  const choose = useChooseDesign(id);
  const [chosen, setChosen] = useState(data.design);
  const design = designs.data?.find((one) => one.id === chosen) ?? designs.data?.[0];
  const room = useRef<HTMLDivElement>(null);
  const bodies = useRef(new Map<string, HTMLElement>());
  const register = useCallback((name: string, body: HTMLElement) => void bodies.current.set(name, body), []);

  const [mode, setMode] = useState<"view" | "edit">("edit");
  const [loaded, setLoaded] = useState(data); // The document whose text is on the page
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  if (!touched && data !== loaded) setLoaded(data); // Newer text from the server, but never over the person's own

  const save = useAutosave(id, loaded.report_id, () => loaded.sheets.map((sheet) => ({ ...sheet, html: bodies.current.get(sheet.id)?.innerHTML ?? sheet.html })));
  const edited = touched || loaded.edited;

  const change = () => {
    setTouched(true);
    setProblem("");
    save.changed();
  };
  const goBack = () => {
    setProblem("");
    save
      .replace(async () => {
        const original = await restore.mutateAsync();
        client.setQueryData(keys.document(id), original);
        setTouched(false);
        setLoaded({ ...original }); // Always a new object, so the sheets are filled again
      })
      .catch((error: unknown) => setProblem(messageOf(error)));
  };
  const takeDesign = (name: string) => {
    const before = chosen;
    setProblem("");
    setChosen(name); // Shown at once. The words on the page stay as they are, also if they aren't saved yet
    choose.mutate(name, { onError: (error) => (setChosen(before), setProblem(messageOf(error))) });
  };
  const getFile = async (kind: "pdf" | "docx") => {
    setProblem("");
    setBusy(true);
    try {
      if (await save.flush()) await download(`/api/cases/${id}/report/document/${kind}`, `report.${kind}`);
      else if (!save.outdated()) setProblem("We couldn't save your last changes, so the file would miss them. Please try again.");
    } catch (error) {
      setProblem(messageOf(error));
    } finally {
      setBusy(false);
    }
  };
  const openNewest = async () => {
    await client.invalidateQueries({ queryKey: keys.case(id) });
    window.location.reload();
  };

  const back = `/cases/${id}/report`;
  return (
    <main
      className="ed"
      onKeyDown={(event) => {
        if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
          event.preventDefault();
          void save.flush();
        }
      }}
    >
      <div className="edbar">
        <div className="row">
          <Link
            className="btn sq"
            href={back}
            onNavigate={(event) => {
              event.preventDefault();
              void save.flush().finally(() => router.push(back));
            }}
          >
            Back
          </Link>
          <div className="grow">
            <h1>
              {shortName(current.company.legal_name)}, {GOAL_NAMES[current.goal].toLowerCase()} report
            </h1>
            <p className="hint" role="status">
              {statusWords(save.state, edited)}
            </p>
          </div>
          {edited && save.state.step !== "outdated" && (
            <Confirm className="btn sq" label="Go back to the original" title="Go back to the original?" words="This deletes your version for good and shows the report as the agents wrote it." action="Delete my version" disabled={restore.isPending} onConfirm={goBack} />
          )}
          <div className="modes" role="group" aria-label="View or edit">
            <button type="button" aria-pressed={mode === "view"} onClick={() => setMode("view")}>
              View
            </button>
            <button type="button" aria-pressed={mode === "edit"} onClick={() => setMode("edit")}>
              Edit
            </button>
          </div>
          {designs.data && (
            <label className="look">
              Design
              <select className="field" value={design?.id} onChange={(event) => takeDesign(event.target.value)}>
                {designs.data.map((one) => (
                  <option key={one.id} value={one.id} title={one.look}>
                    {one.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button className="btn sq" type="button" disabled={busy || choose.isPending} onClick={() => void getFile("docx")}>
            Word
          </button>
          <button className="btn main" type="button" disabled={busy || choose.isPending} onClick={() => void getFile("pdf")}>
            {busy ? "Making the file…" : "Download PDF"}
          </button>
        </div>
        {save.state.step === "outdated" && (
          <p className="note" role="alert">
            {save.state.words} Copy any text that you want to keep first.{" "}
            <button className="linkish" type="button" onClick={openNewest}>
              Open the newest report
            </button>
          </p>
        )}
        {problem && (
          <p className="note" role="alert">
            {problem}
          </p>
        )}
        {mode === "edit" && <Toolbar />}
      </div>
      <div className="edroom">
        <Outline sheets={loaded.sheets} room={room} />
        <div className="sheets" ref={room} style={lookOf(design)}>
          {loaded.sheets.map((sheet, index) => (
            <SheetPage key={sheet.id} index={index} loaded={loaded} design={design} footnote={touched ? EDITED : loaded.footnote} editing={mode === "edit"} register={register} onChange={change} />
          ))}
        </div>
      </div>
    </main>
  );
}
