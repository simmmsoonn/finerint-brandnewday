import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";
import { DESIGNS } from "@/lib/designs";

/** Opens a list of designs. Choosing one opens the report in it, to read, edit and download. */
export function DesignPicker({ id }: { id: string }) {
  const [open, setOpen] = useState(false);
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
  }, [open]);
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
        <ul className="dlist" id={list} aria-label="Designs">
          {DESIGNS.map(({ name, label }) => (
            <li key={name}>
              <Link href={`/cases/${id}/report/edit?design=${name}`}>
                {/* Small still pictures, so there is nothing for next/image to do */}
                <img src={`/designs/${name}-small.png`} alt="" width={240} height={170} />
                {label}
              </Link>
            </li>
          ))}
        </ul>
      )}
      <p className="hint">The content is the same in every design.</p>
    </div>
  );
}
