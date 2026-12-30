/** Reads the chat's ```bars block: one "label | value | level" on each line (section 6 of CHATBOT_RESPONSE_GUIDE.md). */
export type BarLevel = "healthy" | "warning" | "high" | "none";
export type Bar = { label: string; value: string; level: BarLevel; width: number };

const LEVELS: readonly string[] = ["healthy", "warning", "high", "none"];
const SCALES: Record<string, number> = { thousand: 1e3, million: 1e6, billion: 1e9, trillion: 1e12 };

/** "RMB 5,403.5 million" is 5403500000 of the unit "rmb". */
function measure(value: string): { size: number; unit: string } | null {
  const found = value.match(/\d[\d,]*(?:\.\d+)?/g);
  if (found?.length !== 1) return null;
  let size = Number(found[0].replaceAll(",", ""));
  const unit = value
    .replace(found[0], " ")
    .toLowerCase()
    .replace(/\b(thousand|million|billion|trillion)\b/g, (word) => ((size *= SCALES[word]!), " "))
    .replace(/[-−–()\s]+/g, " ")
    .trim();
  return Number.isFinite(size) ? { size, unit } : null;
}

const lines = (text: string) =>
  text
    .split("\n")
    .map((line) => line.trim().replace(/^\||\|$/g, "").split("|").map((part) => part.trim()))
    .filter((parts) => parts.some(Boolean));

/** The bars, or null if the block breaks a rule. Then show barLines instead. */
export function parseBars(text: string): Bar[] | null {
  const rows = lines(text);
  if (rows.length < 2 || rows.length > 4) return null;
  const read = rows.map((parts) => {
    const [label, value, level = ""] = parts;
    const size = parts.length === 3 && label && value && LEVELS.includes(level.toLowerCase()) ? measure(value) : null;
    return size && { label: label!, value: value!, level: level.toLowerCase() as BarLevel, ...size };
  });
  if (!read.every((row) => row !== null) || new Set(read.map((row) => row.unit)).size > 1) return null;
  const largest = Math.max(...read.map((row) => row.size));
  return read.map(({ label, value, level, size }) => ({ label, value, level, width: largest && size ? Math.max(1, Math.round((size / largest) * 100)) : 0 }));
}

/** The same lines as plain words, for a block that can't be drawn. */
export const barLines = (text: string): string[] =>
  lines(text).map(([label, ...rest]) => {
    const words = rest.filter((part) => part && part.toLowerCase() !== "none");
    return words.length ? `${label}: ${words.join(", ")}` : label!;
  });
