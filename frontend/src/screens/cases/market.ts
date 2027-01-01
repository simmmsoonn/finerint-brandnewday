/** The Hong Kong market bar on "My cases": real closing prices of the ten largest shares, from the backend. */
import type { MarketShare } from "@/api/types";
import { day } from "@/lib/report";

export type Sector = MarketShare["sector"] | "all";
const SECTORS: { key: Sector; words: string }[] = [
  { key: "all", words: "All" },
  { key: "technology", words: "Technology" },
  { key: "finance", words: "Banks and finance" },
  { key: "other", words: "Other sectors" },
];
/** Only the groups that have a share. */
export const sectorsOf = (shares: MarketShare[]) => SECTORS.filter(({ key }) => key === "all" || shares.some((share) => share.sector === key));

export const signed = (change: number) => `${change < 0 ? "−" : change > 0 ? "+" : ""}${Math.abs(change).toFixed(2)}%`;
/** "Close, 30 Dec 2026". A share that is behind the others says its own day. */
export const closeWords = (date: string | null | undefined) => (date ? `Close, ${day(date)}` : "");

/** The small line of a tile as a path in a box of 100 by 24, and the same closed at the bottom for its shade. Null for a single price. */
export function linePath(line: number[]): { stroke: string; shade: string } | null {
  if (line.length < 2) return null;
  const [low, high] = [Math.min(...line), Math.max(...line)];
  const stroke = line.map((value, at) => `${at ? "L" : "M"}${((at / (line.length - 1)) * 100).toFixed(1)} ${(22 - ((value - low) / (high - low || 1)) * 20).toFixed(1)}`).join("");
  return { stroke, shade: `${stroke}L100 24L0 24Z` };
}

/** TradingView's own small box with the Hang Seng Index. It is free to show, and our price service doesn't have the index. Shares of this exchange may not be shown in it. */
export const INDEX_BOX = `https://s.tradingview.com/embed-widget/single-quote/?locale=en#${encodeURIComponent(JSON.stringify({ symbol: "HSI:HSI", width: "100%", height: 96, colorTheme: "light", isTransparent: true }))}`;
