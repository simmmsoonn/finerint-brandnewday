/** The looks a report can have. The backend draws the same ones in the PDF (app/export/designs.py), and styles/designs.css draws them in the editor. */
import type { paths } from "@/api/schema";

export type DesignName = NonNullable<NonNullable<paths["/api/cases/{case_id}/report/document/pdf"]["get"]["parameters"]["query"]>["design"]>;
export type Design = { name: DesignName; label: string };

export const DESIGNS: Design[] = [
  { name: "house", label: "House Style" },
  { name: "nightline", label: "Nightline" },
  { name: "broadsheet", label: "Broadsheet" },
  { name: "mosaic", label: "Mosaic" },
  { name: "gallery", label: "Gallery" },
  { name: "panorama", label: "Panorama" },
  { name: "orbit", label: "Orbit" },
  { name: "dusk", label: "Dusk" },
  { name: "brick", label: "Brick" },
  { name: "cobalt", label: "Cobalt" },
  { name: "tide", label: "Tide" },
  { name: "pine", label: "Pine" },
  { name: "graphite", label: "Graphite" },
];

/** The design that an address names. Anything unknown is our own. */
export const designOf = (name: string | null): Design => DESIGNS.find((design) => design.name === name) ?? DESIGNS[0]!;

const seenKey = (id: string) => `last-design:${id}`;

/** Keeps the design that a report was opened in, in this browser. It is only a reminder, so a browser that refuses to store it is fine. */
export function rememberDesign(id: string, name: DesignName) {
  try {
    localStorage.setItem(seenKey(id), name);
  } catch {
    // Nothing to do
  }
}

/** The design that this report was last opened in, or null. */
export function lastDesign(id: string): Design | null {
  try {
    const name = localStorage.getItem(seenKey(id));
    return DESIGNS.find((design) => design.name === name) ?? null;
  } catch {
    return null;
  }
}
