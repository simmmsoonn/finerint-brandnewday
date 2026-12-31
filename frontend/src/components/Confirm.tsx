"use client";
import { useRef } from "react";
import "@/styles/confirm.css";

/** A button that asks before it does something that can't be undone. */
export function Confirm({ className = "btn", label, title, words, action, disabled, onConfirm }: { className?: string; label: string; title: string; words: string; action: string; disabled?: boolean; onConfirm: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button className={className} type="button" disabled={disabled} onClick={() => dialog.current?.showModal()}>
        {label}
      </button>
      <dialog className="confirm" ref={dialog} aria-label={title}>
        <h2>{title}</h2>
        <p>{words}</p>
        <div className="row">
          <button className="btn" type="button" onClick={() => dialog.current?.close()}>
            Cancel
          </button>
          <button
            className="btn stop"
            type="button"
            onClick={() => {
              dialog.current?.close();
              onConfirm();
            }}
          >
            {action}
          </button>
        </div>
      </dialog>
    </>
  );
}
