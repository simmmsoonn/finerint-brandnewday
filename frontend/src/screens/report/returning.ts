/** Remembers where a person was in the report, so that "Close" on a source brings them back to the same place. */
const key = (id: string) => `report-place:${id}`;
type Place = { top: number; panels?: number[]; open: string[]; tab: string };
const panels = () => [...document.querySelectorAll(".work>.panel")]; // Each scrolls by itself. On a small screen the page does

export function rememberPlace(id: string, tab: string) {
  const open = [...document.querySelectorAll<HTMLDetailsElement>("details[id][open]")].map((item) => item.id);
  sessionStorage.setItem(key(id), JSON.stringify({ top: window.scrollY, panels: panels().map((panel) => panel.scrollTop), open, tab } satisfies Place));
}

/** The report's address, with the tab that was open. */
export function reportPath(id: string): string {
  const saved = typeof window === "undefined" ? null : sessionStorage.getItem(key(id));
  return `/cases/${id}/report${saved && (JSON.parse(saved) as Place).tab === "chat" ? "?tab=chat" : ""}`;
}

/** Opens the same parts and scrolls to the same place, once. A link to one part of the report (#actions) wins. */
export function restorePlace(id: string) {
  const saved = sessionStorage.getItem(key(id));
  sessionStorage.removeItem(key(id));
  const target = window.location.hash && document.getElementById(window.location.hash.slice(1));
  if (target) {
    if (target instanceof HTMLDetailsElement) target.open = true;
    target.scrollIntoView();
  } else if (saved) {
    const place = JSON.parse(saved) as Place;
    for (const name of place.open) document.getElementById(name)?.setAttribute("open", "");
    window.scrollTo(0, place.top);
    panels().forEach((panel, index) => panel.scrollTo(0, place.panels?.[index] ?? 0));
  }
}
