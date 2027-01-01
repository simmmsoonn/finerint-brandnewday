import { useRef, useState } from "react";
import { useMarket } from "@/api/hooks";
import { closeWords, INDEX_BOX, linePath, sectorsOf, signed, type Sector } from "./market";

/** The ten largest Hong Kong shares above the cases, with their last closing prices. Without prices the bar isn't there. */
export function MarketBar() {
  const market = useMarket();
  const [sector, setSector] = useState<Sector>("all");
  const row = useRef<HTMLUListElement>(null);
  const shares = market.data?.shares ?? [];
  if (!shares.length) return market.data?.updating ? <p className="market hint">Getting the latest Hong Kong prices…</p> : null;
  const { day, updating } = market.data!;
  const move = (way: 1 | -1) => row.current?.scrollBy({ left: way * row.current.clientWidth * 0.7, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  return (
    <section className="market" aria-labelledby="market-title">
      <div className="mhead">
        <h2 id="market-title">Hong Kong market</h2>
        <small title="The ten largest companies of the Hang Seng Index by weight. Closing prices from Marketstack. The line shows about one month.">
          10 largest shares · {closeWords(day)}
          {updating && " · updating…"}
        </small>
        <div className="mtabs" role="group" aria-label="Which shares to show">
          {sectorsOf(shares).map(({ key, words }) => (
            <button key={key} type="button" aria-pressed={sector === key} onClick={() => setSector(key)}>
              {words}
            </button>
          ))}
        </div>
        <div className="marrows">
          <button type="button" aria-label="Earlier shares" onClick={() => move(-1)}>
            ‹
          </button>
          <button type="button" aria-label="More shares" onClick={() => move(1)}>
            ›
          </button>
        </div>
      </div>
      <ul className="tiles" ref={row} tabIndex={0} aria-label="Shares">
        <li className="tile index">
          <iframe src={INDEX_BOX} title="Hang Seng Index, by TradingView" sandbox="allow-scripts allow-same-origin allow-popups" referrerPolicy="no-referrer" scrolling="no" />
        </li>
        {shares
          .filter((share) => sector === "all" || share.sector === sector)
          .map((share) => {
            const path = linePath(share.history);
            const down = (share.change ?? 0) < 0;
            return (
              <li key={share.code} className={`tile${down ? " down" : ""}`}>
                <p>
                  <b>{share.name}</b>
                  <span>{share.code}</span>
                </p>
                <p>
                  <strong>{share.price}</strong>
                  {share.change != null && <em className={share.change < 0 ? "fell" : undefined}>{signed(share.change)}</em>}
                </p>
                {share.day !== day && <p className="late">{closeWords(share.day)}</p>}
                {path && (
                  <svg viewBox="0 0 100 24" preserveAspectRatio="none" aria-hidden>
                    <path className="shade" d={path.shade} />
                    <path className="line" d={path.stroke} />
                  </svg>
                )}
              </li>
            );
          })}
      </ul>
    </section>
  );
}
