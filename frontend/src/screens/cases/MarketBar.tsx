import { useRef, useState } from "react";
import { linePath, SAMPLE_DAY, SECTORS, signed, tilesOf, type Sector } from "./market";

/** The Hong Kong market above the cases. Sample data, and labelled so. */
export function MarketBar() {
  const [sector, setSector] = useState<Sector | "all">("all");
  const row = useRef<HTMLUListElement>(null);
  const move = (way: 1 | -1) => row.current?.scrollBy({ left: way * row.current.clientWidth * 0.7, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  return (
    <section className="market" aria-labelledby="market-title">
      <div className="mhead">
        <h2 id="market-title">Hong Kong market</h2>
        <span className="tag medium">Sample data</span>
        <small>Close, {SAMPLE_DAY}</small>
        <div className="mtabs" role="group" aria-label="Which shares to show">
          {SECTORS.map(({ key, words }) => (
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
        {tilesOf(sector).map((tile) => {
          const path = linePath(tile.line);
          const down = tile.change < 0;
          return (
            <li key={tile.name} className={`tile${tile.code ? "" : " index"}${down ? " down" : ""}`}>
              <p>
                <b>{tile.name}</b>
                <span>{tile.code}</span>
              </p>
              <p>
                <strong>{tile.value}</strong>
                <em>{signed(tile.change)}</em>
              </p>
              <svg viewBox="0 0 100 24" preserveAspectRatio="none" aria-hidden>
                <path className="shade" d={path.shade} />
                <path className="line" d={path.stroke} />
              </svg>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
