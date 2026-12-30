"use client";
import { useEffect, useState, type RefObject } from "react";
import type { Sheet } from "@/api/types";

/** The list of sheets. The one being read is marked. */
export function Outline({ sheets, room }: { sheets: Sheet[]; room: RefObject<HTMLElement | null> }) {
  const [now, setNow] = useState(sheets[0]?.id);
  useEffect(() => {
    const box = room.current;
    if (!box) return;
    const mark = () => {
      const line = box.getBoundingClientRect().top + box.clientHeight / 3;
      const atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 2;
      const seen = sheets.filter((sheet) => atEnd || (document.getElementById(sheet.id)?.getBoundingClientRect().top ?? Infinity) <= line);
      setNow((seen.at(-1) ?? sheets[0])?.id);
    };
    mark();
    box.addEventListener("scroll", mark, { passive: true });
    return () => box.removeEventListener("scroll", mark);
  }, [sheets, room]);
  return (
    <nav className="outline" aria-label="Report outline">
      <h2>Outline</h2>
      {sheets.map((sheet) => (
        <a
          key={sheet.id}
          href={`#${sheet.id}`}
          aria-current={sheet.id === now ? "true" : undefined}
          onClick={(event) => {
            event.preventDefault();
            document.getElementById(sheet.id)?.scrollIntoView(); // Smooth, from the stylesheet
          }}
        >
          {sheet.title}
        </a>
      ))}
    </nav>
  );
}
