"use client";
import { useEffect, useId, useRef } from "react";
import { useDeleteCase } from "@/api/hooks";
import type { Case } from "@/api/types";
import { ErrorNote } from "@/components/Page";
import { caseTitle } from "@/lib/words";

/** Asks before a case is deleted. Escape and "Keep it" both close it. */
export function DeleteCase({ item, onClose }: { item: Case; onClose: () => void }) {
  const box = useRef<HTMLDialogElement>(null);
  const title = useId();
  const remove = useDeleteCase(item.id);
  useEffect(() => {
    if (!box.current?.open) box.current?.showModal();
  }, []);
  return (
    <dialog className="ask" ref={box} aria-labelledby={title} onCancel={(event) => remove.isPending && event.preventDefault()} onClose={onClose}>
      <h2 id={title}>Delete this case?</h2>
      <p>
        <b>{caseTitle(item)}</b>
      </p>
      <p>This deletes the case, its files and its report for good. It can&apos;t be undone.</p>
      <ErrorNote error={remove.error} />
      <div className="row">
        <button className="btn" type="button" autoFocus disabled={remove.isPending} onClick={() => box.current?.close()}>
          Keep it
        </button>
        <button className="btn stop" type="button" disabled={remove.isPending} onClick={() => remove.mutate(undefined, { onSuccess: onClose })}>
          {remove.isPending ? "Deleting…" : "Delete for good"}
        </button>
      </div>
    </dialog>
  );
}
