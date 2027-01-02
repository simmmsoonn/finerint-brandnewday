"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useLayoutEffect, useMemo, useState, type KeyboardEvent } from "react";
import { useReport } from "@/api/hooks";
import type { ReportView } from "@/api/types";
import { Problem } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { ENDED, olderVersion } from "@/lib/report";
import { casePath } from "@/lib/words";
import { ChatPanel } from "@/screens/chat/ChatPanel";
import { StageSkeleton } from "@/screens/skeletons/StageSkeleton";
import { ReportWaiting } from "@/screens/skeletons/waiting";
import "@/styles/report.css";
import { Analysis } from "./Analysis";
import { BackToTop } from "./BackToTop";
import { Decision } from "./Decision";
import { ReportData } from "./parts";
import { rememberPlace, restorePlace } from "./returning";
import { Sources } from "./Sources";
import { OlderNote } from "./VersionPicker";

export function ReportScreen({ id }: { id: string }) {
  const version = Number(useSearchParams().get("version")) || undefined;
  const report = useReport(id, version);
  const router = useRouter();
  const current = report.data?.case;
  const running = current && !ENDED.has(current.stage);
  const fresh = !report.isFetching; // A kept answer can be from before the run ended
  useEffect(() => {
    if (running && fresh) router.replace(current.stage === "intake" || current.stage === "awaiting_approval" || current.stage === "out_of_scope" ? casePath(current) : `/cases/${id}/research`);
  }, [running, fresh, current, router, id]);
  if (running) return <StageSkeleton current={current} />;
  if (!report.data && !report.isError) return <ReportWaiting />;
  return (
    <Shell page="report" current={current} step="report">
      {report.data ? <Loaded view={report.data} /> : <Problem error={report.error} retry={() => report.refetch()} />}
    </Shell>
  );
}

type Tab = "analysis" | "chat";
const TABS: [Tab, string][] = [
  ["analysis", "Analysis"],
  ["chat", "Chat"],
];

function Loaded({ view }: { view: ReportView }) {
  const { id } = view.case;
  const facts = useMemo(() => new Map(view.facts.map((fact) => [fact.id, fact])), [view.facts]);
  const data = useMemo(() => ({ view, facts }), [view, facts]);
  const older = olderVersion(view);
  const tab: Tab = useSearchParams().get("tab") === "chat" && !older ? "chat" : "analysis"; // The chat is about the newest version
  const [chatted, setChatted] = useState(tab === "chat"); // From the first visit on, the chat stays in the page
  if (tab === "chat" && !chatted) setChatted(true);
  useLayoutEffect(() => restorePlace(id), [id]);

  const show = (name: Tab) => window.history.replaceState(null, "", `/cases/${id}/report${name === "chat" ? "?tab=chat" : ""}`);
  const arrows = (event: KeyboardEvent) => {
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    const next: Tab = tab === "chat" ? "analysis" : "chat";
    show(next);
    document.getElementById(`tab-${next}`)?.focus();
  };
  return (
    <ReportData value={data}>
      <main className="work" onClickCapture={(event) => (event.target as Element).closest("a[href*='/source/'],a[href*='/report/edit'],button.file") && rememberPlace(id, tab)}>
        <Sources />
        <article className={tab === "chat" ? "panel stack chatting" : "panel stack"}>
          {older ? <OlderNote view={view} /> : <div className="tabs" role="tablist" aria-label="Report views" onKeyDown={arrows}>
            {TABS.map(([name, words]) => (
              <button key={name} id={`tab-${name}`} type="button" role="tab" aria-selected={tab === name} aria-controls={`view-${name}`} tabIndex={tab === name ? 0 : -1} onClick={() => show(name)}>
                {words}
              </button>
            ))}
          </div>}
          <div id="view-analysis" role="tabpanel" aria-labelledby="tab-analysis" hidden={tab !== "analysis"}>
            <Analysis />
          </div>
          <div id="view-chat" role="tabpanel" aria-labelledby="tab-chat" hidden={tab !== "chat"}>
            {chatted && <ChatPanel current={view.case} />}
          </div>
        </article>
        <Decision />
        <BackToTop />
      </main>
    </ReportData>
  );
}
