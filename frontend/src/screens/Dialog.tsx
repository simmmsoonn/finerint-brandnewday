"use client";
import { useEffect, useRef, type ReactNode } from "react";

/** A small window over the screen. The browser keeps the keyboard inside it, and Escape closes it. Style: .dlg in the screen's stylesheet. */
export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const shown = box.current;
    shown?.showModal();
    return () => shown?.close();
  }, []);
  return (
    <dialog ref={box} className="dlg" aria-labelledby="dlg-title" onCancel={(event) => (event.preventDefault(), onClose())}>
      <h2 id="dlg-title">{title}</h2>
      {children}
    </dialog>
  );
}
