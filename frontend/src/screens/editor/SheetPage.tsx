"use client";
import { useLayoutEffect, useRef, type ClipboardEvent, type DragEvent, type MouseEvent } from "react";
import type { Design, ReportDocument } from "@/api/types";
import { chartSvg } from "./chart";

/** The night skyline on the cover, from the approved design. */
const Skyline = () => (
  <svg viewBox="0 0 760 470" preserveAspectRatio="xMidYMax slice" aria-hidden>
    <rect width="760" height="470" style={{ fill: "var(--d-dark,#1a1d22)" }} />
    <circle cx="560" cy="250" r="82" style={{ fill: "var(--d-accent,#b93a17)" }} />
    <path d="M0 330h50V240h46v90h30V200h52v130h26v-60h40v60h22V130l24-26 24 26v200h30v-90h58v90h24V180h44v150h34v-74h48v74h26V214h50v116h40v-50h44v50h52v140H0z" fill="#3a4049" />
    <path d="M0 372h760v98H0z" fill="#262b32" />
  </svg>
);

/** Pasted text comes in without its old look. */
function pastePlain(event: ClipboardEvent) {
  event.preventDefault();
  document.execCommand("insertText", false, event.clipboardData.getData("text/plain"));
}
/** Files and pages dragged in could bring anything, so only text from the report itself can be moved. */
let dragging = false;
const refuseOutside = (event: DragEvent) => {
  if (!dragging) event.preventDefault();
};

/** "[1, p.96]" jumps to its row in the list of sources. While editing, a click only places the cursor. */
function followSource(event: MouseEvent) {
  const place = (event.target as Element).closest("a")?.getAttribute("href");
  if (!place?.startsWith("#")) return;
  event.preventDefault();
  document.getElementById(place.slice(1))?.scrollIntoView({ block: "center" });
}

/**
 * One sheet of paper. The frame is ours, and the text comes from the server, which has already cleaned it.
 * React puts the text in once for each `loaded` document. After that the page itself holds the person's text, so a new render never touches it.
 */
export function SheetPage({ index, loaded, design, footnote, editing, register, onChange }: { index: number; loaded: ReportDocument; design: Design | undefined; footnote: string; editing: boolean; register: (id: string, body: HTMLElement) => void; onChange: () => void }) {
  const body = useRef<HTMLDivElement>(null);
  const sheet = loaded.sheets[index]!;
  useLayoutEffect(() => {
    body.current!.innerHTML = loaded.sheets[index]!.html;
    register(loaded.sheets[index]!.id, body.current!);
  }, [loaded, index, register]);
  // A chart is only a name in the text. It is drawn here in the colours of the design, and never saved
  useLayoutEffect(() => {
    if (!design) return;
    body.current!.querySelectorAll<HTMLElement>(".chart[data-chart]").forEach((place) => {
      const chart = loaded.charts.find((one) => one.id === place.dataset.chart);
      place.contentEditable = "false";
      place.innerHTML = chart ? chartSvg(chart, design) : "";
    });
  }, [loaded, design, index]);

  const cover = index === 0;
  const [label, decision] = loaded.verdict.includes(": ") ? loaded.verdict.split(/: (.*)/) : ["Decision", loaded.verdict];
  return (
    <section className={cover ? `sheet cover cover-${design?.cover ?? "skyline"}` : "sheet"} id={sheet.id} aria-label={sheet.title}>
      {cover ? (
        <div className={`sky ${design?.cover ?? ""}`}>
          {design?.photo ? <img className="photo" src={`/designs/${design.photo}`} alt="" /> : <Skyline />}
          <p className="skytop">
            <b>{loaded.kind}</b>
            <span>{loaded.date}</span>
          </p>
          <p className="stamp">
            <small>{label}</small>
            <b>{decision}</b>
          </p>
        </div>
      ) : (
        <header className="phead">
          <span>
            <b>{loaded.company}</b> {decision}
          </span>
          <span>{loaded.kind}</span>
        </header>
      )}
      <div
        className="pbody"
        ref={body}
        contentEditable={editing}
        suppressContentEditableWarning
        spellCheck={editing}
        role={editing ? "textbox" : undefined}
        aria-multiline={editing ? true : undefined}
        aria-label={editing ? `Report page ${index + 1}` : undefined}
        onInput={onChange}
        onClick={editing ? undefined : followSource}
        onPaste={pastePlain}
        onDragStart={() => (dragging = true)}
        onDragEnd={() => (dragging = false)}
        onDrop={refuseOutside}
      />
      <footer className="pfoot">
        <span>
          <b>Draft recommendation. Not advice.</b>
          <br />
          {footnote}
        </span>
        <span>{index + 1}</span>
      </footer>
    </section>
  );
}
