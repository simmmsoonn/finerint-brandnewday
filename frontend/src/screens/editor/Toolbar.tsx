"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";

const Icon = ({ d }: { d: string }) => (
  <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
    <path d={d} />
  </svg>
);

type Tool = { name: string; command: string; value?: string; look: ReactNode; toggles?: boolean };
const HISTORY: Tool[] = [
  { name: "Undo", command: "undo", look: <Icon d="M4 7h7a4 4 0 0 1 0 8H7M7 4L4 7l3 3" /> },
  { name: "Redo", command: "redo", look: <Icon d="M14 7H7a4 4 0 0 0 0 8h4M11 4l3 3-3 3" /> },
];
const LETTERS: Tool[] = [
  { name: "Bold", command: "bold", look: <b>B</b>, toggles: true },
  { name: "Italic", command: "italic", look: <i>I</i>, toggles: true },
  { name: "Underline", command: "underline", look: <u>U</u>, toggles: true },
  { name: "Highlight", command: "hiliteColor", value: "#ffd9b8", look: <Icon d="M3 15h12M6 11l5-8 3 2-5 8H6z" />, toggles: true },
];
const LAYOUT: Tool[] = [
  { name: "Align left", command: "justifyLeft", look: <Icon d="M3 4h12M3 8h8M3 12h12M3 16h8" />, toggles: true },
  { name: "Align centre", command: "justifyCenter", look: <Icon d="M3 4h12M5 8h8M3 12h12M5 16h8" />, toggles: true },
  { name: "Bulleted list", command: "insertUnorderedList", look: <Icon d="M7 5h8M7 9h8M7 13h8M3 5h.010M3 9h.010M3 13h.010" />, toggles: true },
  { name: "Numbered list", command: "insertOrderedList", look: <span style={{ fontSize: 13, fontWeight: 600 }}>1.</span>, toggles: true },
];
const TOOLS = [...HISTORY, ...LETTERS, ...LAYOUT];

/** "rgb(255, 217, 184)", which is how a browser gives #ffd9b8 back. */
const MARKED = /255,\s*217,\s*184/;
const element = (node: Node | null) => (node instanceof Element ? node : node?.parentElement);
const isOn = ({ command, value }: Tool) => (value ? MARKED.test(document.queryCommandValue("backColor")) || Boolean(element(getSelection()?.anchorNode ?? null)?.closest("mark")) : document.queryCommandState(command));

/** The part of the report that the cursor is in, or null. */
const editedPage = () => element(getSelection()?.anchorNode ?? null)?.closest<HTMLElement>(".pbody[contenteditable=true]") ?? null;

/**
 * The editing buttons. They use the browser's own editing commands (execCommand). These are old, but every browser has
 * them, and they are the only way to change the text and keep the browser's undo.
 */
export function Toolbar() {
  const [on, setOn] = useState<ReadonlySet<string>>(new Set());
  const [block, setBlock] = useState("p");
  const place = useRef<Range | null>(null);

  const look = () => {
    const page = editedPage();
    if (!page) return;
    place.current = getSelection()!.getRangeAt(0).cloneRange();
    const names = TOOLS.filter((tool) => tool.toggles && isOn(tool)).map((tool) => tool.name);
    setOn((old) => (old.size === names.length && names.every((name) => old.has(name)) ? old : new Set(names)));
    const heading = element(getSelection()!.anchorNode)?.closest("h1,h2,h3");
    setBlock(heading && page.contains(heading) ? heading.tagName.toLowerCase() : "p");
  };
  useEffect(() => {
    // Plain tags such as <b>, and a <p> for each new line
    document.execCommand("styleWithCSS", false, "false");
    document.execCommand("defaultParagraphSeparator", false, "p");
    document.addEventListener("selectionchange", look);
    return () => document.removeEventListener("selectionchange", look);
  }, []);

  /** Puts the cursor back in the report first, because the style list or the keyboard may have taken it away. */
  const run = (command: string, value?: string) => {
    if (!editedPage() || document.activeElement !== editedPage()) {
      const range = place.current;
      const page = element(range?.startContainer ?? null)?.closest<HTMLElement>(".pbody[contenteditable=true]");
      if (!range || !page) return;
      page.focus({ preventScroll: true });
      const selection = getSelection();
      selection?.removeAllRanges();
      selection?.addRange(range);
    }
    document.execCommand(command, false, value);
    look();
  };

  const button = (tool: Tool) => (
    <button
      key={tool.name}
      className="tb"
      type="button"
      aria-label={tool.name}
      title={tool.name}
      aria-pressed={tool.toggles ? on.has(tool.name) : undefined}
      onMouseDown={(event) => event.preventDefault()}
      onClick={() => run(tool.command, tool.value && on.has(tool.name) ? "transparent" : tool.value)}
    >
      {tool.look}
    </button>
  );
  return (
    <div className="tools" role="toolbar" aria-label="Edit the report">
      {HISTORY.map(button)}
      <span className="tsep" />
      <select className="tsel" aria-label="Text style" value={block} onChange={(event) => run("formatBlock", event.target.value)}>
        <option value="h1" hidden>
          Title
        </option>
        <option value="p">Normal text</option>
        <option value="h2">Heading</option>
        <option value="h3">Small heading</option>
      </select>
      <span className="tsep" />
      {LETTERS.map(button)}
      <span className="tsep" />
      {LAYOUT.map(button)}
    </div>
  );
}
