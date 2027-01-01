/**
 * The Hong Kong market bar on "My cases". These are sample figures from the approved design, and the bar says so: showing live prices of many shares needs a paid market data plan.
 * A case never uses them. Its price comes from the price service or from the person.
 */
export type Sector = "technology" | "finance";
export type Tile = { name: string; code: string; value: string; change: number; sector?: Sector; line: number[] };

export const SAMPLE_DAY = "31 Dec 2026";
export const SECTORS: { key: Sector | "all"; words: string }[] = [
  { key: "all", words: "All" },
  { key: "technology", words: "Technology" },
  { key: "finance", words: "Banks and finance" },
];
export const TILES: Tile[] = [
  { name: "Hang Seng Index", code: "", value: "22,773.48", change: 1.23, line: [8, 7, 9, 8, 10, 11, 10, 12, 11, 13, 12, 11, 13, 14, 13, 15, 14, 16, 15, 17] },
  { name: "Tencent", code: "0700", value: "350.60", change: -0.62, sector: "technology", line: [15, 13, 10, 8, 9, 7, 8, 6, 9, 8, 10, 9, 8, 10, 9, 11, 10, 9, 11, 10] },
  { name: "Alibaba", code: "9988", value: "81.40", change: -0.25, sector: "technology", line: [13, 12, 14, 11, 9, 8, 7, 9, 8, 10, 9, 11, 10, 9, 11, 10, 12, 11, 10, 11] },
  { name: "HSBC", code: "0005", value: "122.30", change: -0.73, sector: "finance", line: [14, 12, 13, 10, 9, 7, 8, 7, 9, 8, 7, 9, 8, 10, 9, 8, 9, 10, 9, 10] },
  { name: "AIA", code: "1299", value: "73.70", change: -0.07, sector: "finance", line: [12, 11, 13, 12, 10, 11, 9, 10, 12, 11, 13, 12, 11, 10, 12, 11, 10, 12, 11, 11] },
  { name: "Meituan", code: "3690", value: "70.05", change: 0.43, sector: "technology", line: [9, 11, 13, 15, 14, 12, 11, 10, 9, 11, 10, 12, 11, 10, 9, 10, 9, 11, 10, 11] },
  { name: "Xiaomi", code: "1810", value: "24.52", change: 1.66, sector: "technology", line: [7, 9, 11, 10, 12, 11, 13, 12, 11, 12, 14, 13, 12, 14, 13, 15, 14, 13, 15, 16] },
  { name: "CCB", code: "0939", value: "10.74", change: 0.66, sector: "finance", line: [9, 8, 10, 12, 13, 11, 10, 8, 9, 11, 13, 12, 10, 9, 11, 10, 12, 11, 10, 12] },
];

/** The index stands first in every group. */
export const tilesOf = (sector: Sector | "all") => TILES.filter((tile) => !tile.sector || sector === "all" || tile.sector === sector);
export const signed = (change: number) => `${change < 0 ? "−" : "+"}${Math.abs(change).toFixed(2)}%`;

/** The small line of a tile as a path in a box of 100 by 24, and the same closed at the bottom for its shade. */
export function linePath(line: number[]): { stroke: string; shade: string } {
  const [low, high] = [Math.min(...line), Math.max(...line)];
  const stroke = line.map((value, at) => `${at ? "L" : "M"}${((at / (line.length - 1)) * 100).toFixed(1)} ${(22 - ((value - low) / (high - low || 1)) * 20).toFixed(1)}`).join("");
  return { stroke, shade: `${stroke}L100 24L0 24Z` };
}
