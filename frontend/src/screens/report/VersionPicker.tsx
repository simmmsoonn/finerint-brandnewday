import type { ReportView } from "@/api/types";
import { olderVersion, reportHref } from "@/lib/report";

/** Goes to another version in place, so that the browser's Back button returns to this one. */
export const openVersion = (view: ReportView, version: number | undefined) => window.history.pushState(null, "", reportHref(view.case.id, version));

/** The report's version as a button. It opens the list of versions: every update and every new run adds one. */
export function VersionPicker({ view }: { view: ReportView }) {
  const own = view.report ? [{ version: view.report.version, available: true }] : [];
  const versions = view.versions?.length ? [...view.versions].reverse() : own; // A backend from before versions were kept sends none
  const newest = versions[0]?.version;
  return (
    <select className="tsel version" aria-label="Report version" value={view.report?.version} onChange={(event) => openVersion(view, Number(event.target.value) === newest ? undefined : Number(event.target.value))}>
      {versions.map(({ version, available }) => (
        <option key={version} value={version} disabled={!available}>
          Version {version}
          {!available && " (not kept)"}
        </option>
      ))}
      {versions.length === 1 && <option disabled>Updates add new versions here</option>}
    </select>
  );
}

/** Stands above an older version, so nobody takes it for the newest. */
export function OlderNote({ view }: { view: ReportView }) {
  const version = olderVersion(view);
  const made = view.versions?.find((one) => one.version === version)?.created_at;
  if (!version) return null;
  return (
    <p className="note" role="status">
      You&apos;re looking at version {version}
      {made && `, from ${new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Hong_Kong" }).format(new Date(made))}`}.{" "}
      <button className="linkish" type="button" onClick={() => openVersion(view, undefined)}>
        Go to the newest version
      </button>
    </p>
  );
}
