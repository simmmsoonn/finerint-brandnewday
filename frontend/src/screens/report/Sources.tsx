import { useRouter } from "next/navigation";
import Link from "next/link";
import { useMutation } from "@tanstack/react-query";
import { useMemo, type ReactNode } from "react";
import { api } from "@/api/client";
import type { PageView } from "@/api/types";
import { FileIcon } from "@/components/icons";
import { ErrorNote } from "@/components/Page";
import { sourceGroups, sourceHref, type SourceRow } from "@/lib/report";
import { plural } from "@/lib/words";
import { useData } from "./parts";

/** Everything that was read for this case. A click opens the page of the first fact it gave, or its first page. */
export function Sources() {
  const { view } = useData();
  const { groups, unused } = useMemo(() => sourceGroups(view), [view]);
  const router = useRouter();
  const open = useMutation({
    mutationFn: (documentId: string) => api<PageView>(`/api/cases/${view.case.id}/documents/${documentId}/first-page`),
    onSuccess: ({ page }) => router.push(sourceHref(view.case.id, page.id)),
  });
  const list = (rows: SourceRow[]) => (
    <ul className="files">
      {rows.map((row) => (
        <li key={row.document.id}>
          <File row={row} caseId={view.case.id} busy={open.isPending} open={() => open.mutate(row.document.id)} />
          <span className="fullname" role="tooltip">
            {row.document.title}
          </span>
        </li>
      ))}
    </ul>
  );
  return (
    <aside className="panel stack sources" aria-label="Sources">
      <h2>Sources</h2>
      <ErrorNote error={open.error} />
      {groups.map((group) => (
        <section key={group.title}>
          <h3>{group.title}</h3>
          {list(group.rows)}
        </section>
      ))}
      {unused.length > 0 && (
        <section>
          <details id="unused">
            <summary className="hint">{plural(unused.length, "more source")} read, but not used</summary>
            {list(unused)}
          </details>
        </section>
      )}
      {!view.sources.length && <p className="hint">No source was read.</p>}
    </aside>
  );
}

function File({ row, caseId, busy, open }: { row: SourceRow; caseId: string; busy: boolean; open: () => void }) {
  const inside: ReactNode = (
    <>
      <FileIcon kind={row.kind} />
      <span>
        <b>{row.name}</b>
        <small>{row.about}</small>
      </span>
    </>
  );
  if (row.fact)
    return (
      <Link className="file" href={sourceHref(caseId, row.fact.page_id, row.fact.id)}>
        {inside}
      </Link>
    );
  return (
    <button className="file" type="button" disabled={busy || !row.document.page_count} onClick={open}>
      {inside}
    </button>
  );
}
