import Link from "next/link";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { DESIGNS, lastDesign } from "@/lib/designs";

const openKey = (id: string) => `designs-open:${id}`;

/** Scrolls the list, and nothing around it, to the design that was opened last. */
function showLast(list: HTMLUListElement | null) {
  const last = list?.querySelector(".last")?.getBoundingClientRect();
  if (list && last) list.scrollTop += last.top - list.getBoundingClientRect().top - (list.clientHeight - last.height) / 2;
}

/** Opens a list of designs. Choosing one opens the report in it, to read, edit and download. The one that was opened last is marked, and the list is still open when a person comes back from it. */
export function DesignPicker({ id, version }: { id: string; version?: number }) {
  const [open, setShown] = useState(() => sessionStorage.getItem(openKey(id)) === "yes");
  const setOpen = useCallback((next: boolean) => {
    setShown(next);
    sessionStorage.setItem(openKey(id), next ? "yes" : "no");
  }, [id]);
  const [last] = useState(() => lastDesign(id));
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const list = useId();
  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => !box.current?.contains(event.target as Node) && setOpen(false);
    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open, setOpen]);
  return (
    <div className="designs" ref={box}>
      <button className="dpick" ref={button} type="button" aria-expanded={open} aria-controls={list} onClick={() => setOpen(!open)}>
        <span>
          <b>View and download report</b>
          <small>Choose a design</small>
        </span>
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M3.5 6L8 10.500 12.500 6" />
        </svg>
      </button>
      {open && (
        <ul className="dlist" id={list} aria-label="Designs" ref={showLast}>
          {DESIGNS.map(({ name, label }) => (
            <li key={name}>
              <Link className={name === last?.name ? "last" : undefined} href={`/cases/${id}/report/edit?design=${name}${version ? `&version=${version}` : ""}`}>
                {/* Small still pictures, so there is nothing for next/image to do */}
                <img src={`/designs/${name}-small.png`} alt="" width={240} height={170} />
                {label}
                {name === last?.name && <small>Last viewed</small>}
              </Link>
            </li>
          ))}
        </ul>
      )}
      <p className="hint">The content is the same in every design.</p>
    </div>
  );
}
