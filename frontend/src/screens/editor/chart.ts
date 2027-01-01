/** Draws a chart of the report from its stored figures. The PDF and the Word file draw the same figures, so a chart is never typed or edited by hand. */
import type { Chart, Design } from "@/api/types";

const WIDE = 632;
const safe = (text: string) => text.replace(/[&<>"]/g, (letter) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[letter]!);
export const shownValue = (value: number, places = 1) => value.toLocaleString("en-US", { minimumFractionDigits: places, maximumFractionDigits: places }).replace("-", "−");
/** A bar that is lighter than the mark on it: 38% of the dark colour on the page. */
export const barColour = ({ dark, page }: Pick<Design, "dark" | "page">) => `#${[1, 3, 5].map((at) => Math.round(parseInt(dark.slice(at, at + 2), 16) * 0.38 + parseInt(page.slice(at, at + 2), 16) * 0.62).toString(16).padStart(2, "0")).join("")}`;

const words = (x: number, y: number, text: string, more = "") => `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" ${more}>${safe(text)}</text>`;

export function chartSvg(chart: Chart, design: Design): string {
  const made = chart.kind === "range" ? ranges(chart, design) : bars(chart, design);
  return `<svg viewBox="0 0 ${WIDE} ${made.tall}" role="img" aria-label="${safe(`${chart.title} ${chart.words}`)}" font-size="12" fill="${design.ink}">${made.body}</svg>`;
}

function ranges(chart: Chart, design: Design) {
  const rows = chart.ranges ?? [];
  const tall = 54 + rows.length * 58;
  const [left, right] = [180, WIDE - 52];
  const all = [...rows.flatMap((row) => [row.low, row.high]), ...(chart.line == null ? [] : [chart.line])];
  const room = (Math.max(...all) - Math.min(...all)) * 0.06 || Math.abs(all[0] ?? 1) * 0.1 || 1;
  const [low, high] = [Math.min(...all) - room, Math.max(...all) + room];
  const at = (value: number) => left + ((value - low) / (high - low)) * (right - left);
  const places = chart.places;
  let body = rows
    .map((row, index) => {
      const y = 48 + index * 58;
      return (
        words(0, y + 16, row.label) +
        `<rect x="${at(row.low)}" y="${y}" width="${Math.max(at(row.high) - at(row.low), 1)}" height="22" fill="${barColour(design)}"/><rect x="${at(row.middle) - 2}" y="${y - 4}" width="4" height="30"/>` +
        words(at(row.low) - 6, y + 16, shownValue(row.low, places), 'text-anchor="end"') +
        words(at(row.high) + 6, y + 16, shownValue(row.high, places)) +
        words(at(row.middle), y - 9, shownValue(row.middle, places), 'text-anchor="middle" font-weight="700"')
      );
    })
    .join("");
  if (chart.line != null) {
    const x = at(chart.line);
    body += `<line x1="${x}" x2="${x}" y1="18" y2="${tall - 4}" stroke="${design.accent}" stroke-width="2" stroke-dasharray="6 4"/>` + words(Math.min(Math.max(x, 110), WIDE - 110), 12, `${chart.line_label}: ${shownValue(chart.line, places)}`, `text-anchor="middle" font-weight="700" fill="${design.accent}"`);
  }
  return { tall, body };
}

function bars(chart: Chart, design: Design) {
  const tall = 230;
  const [labels, series, places] = [chart.labels ?? [], chart.bars ?? [], chart.places];
  const all = [0, ...series.flatMap((one) => one.values.filter((value) => value != null)), ...(chart.line == null ? [] : [chart.line])];
  const [top, bottom] = [Math.max(...all), Math.min(...all)];
  const scale = (tall - 84 - (bottom < 0 ? 16 : 0)) / (top - bottom || 1);
  const zero = 44 + top * scale;
  const fills = [design.ink, barColour(design), design.accent];
  const each = WIDE / Math.max(labels.length, 1);
  const wide = Math.min(72, (each * 0.72) / Math.max(series.length, 1));
  let body = labels
    .map(
      (label, group) =>
        words(each * (group + 0.5), tall - 8, label, 'text-anchor="middle"') +
        series
          .map((one, place) => {
            const value = one.values[group];
            const x = each * (group + 0.5) + (place - series.length / 2) * wide;
            if (value == null) return words(x + wide / 2, zero - 5, "Not found", 'text-anchor="middle" font-size="10" fill="#555a63"');
            return `<rect x="${x + 2}" y="${Math.min(zero, zero - value * scale)}" width="${wide - 4}" height="${Math.abs(value * scale)}" fill="${fills[place % 3]}"/>` + words(x + wide / 2, zero - value * scale + (value < 0 ? 15 : -5), shownValue(value, places), 'text-anchor="middle" font-weight="700"');
          })
          .join(""),
    )
    .join("");
  body += `<line x1="0" x2="${WIDE}" y1="${zero}" y2="${zero}" stroke="#555a63"/>`;
  if (chart.line != null) {
    const y = zero - chart.line * scale;
    body += `<line x1="0" x2="${WIDE}" y1="${y}" y2="${y}" stroke="${design.accent}" stroke-width="2" stroke-dasharray="6 4"/>` + words(WIDE, 12, `- - -  ${chart.line_label}: ${shownValue(chart.line, places)}`, `text-anchor="end" font-weight="700" fill="${design.accent}"`);
  }
  if (series.length > 1) body += series.map((one, place) => `<rect x="${place * 130}" y="3" width="12" height="12" fill="${fills[place % 3]}"/>${words(place * 130 + 18, 13, one.name)}`).join("");
  return { tall, body };
}
