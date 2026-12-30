/** The small pictures inside a finding's card. */
import type { Figure as FigureData, Scale } from "@/lib/report";

const LEVEL_COLOURS = { healthy: "#bcdcc3", warning: "#f3dc8c", high: "#eda9a2" };
const BAR_COLOURS = { good: "#22633d", bad: "#a3161b", plain: "#8d919c" };

export function ScaleBar({ scale }: { scale: Scale }) {
  const shift = scale.marker < 14 ? "0" : scale.marker > 86 ? "-100%" : "-50%"; // The value stays inside the card
  return (
    <>
      <div className="scale" role="img" aria-label={scale.label}>
        {scale.zones.map((zone) => (
          <i key={zone.level} style={{ flex: zone.share, background: LEVEL_COLOURS[zone.level] }} />
        ))}
        <b style={{ left: `${scale.marker}%` }}>
          <span style={{ transform: `translateX(${shift})` }}>{scale.value}</span>
        </b>
      </div>
      <div className="ticks" aria-hidden>
        {scale.zones.map((zone) => (
          <span key={zone.level} style={{ flex: zone.share }}>
            {[zone.tick, { healthy: "Healthy", warning: zone.tick ? "" : "Warning", high: "High" }[zone.level]].filter(Boolean).join(" ")}
          </span>
        ))}
      </div>
    </>
  );
}

export function Figure({ figure }: { figure: FigureData }) {
  return (
    <figure>
      <figcaption>{figure.caption}</figcaption>
      {figure.kind === "scale" && <ScaleBar scale={figure.scale} />}
      {figure.kind === "bars" &&
        figure.bars.map((bar) => (
          <div className="hbar" key={bar.label}>
            <span>{bar.label}</span>
            <div aria-hidden>
              <i style={{ width: `${bar.share}%`, background: BAR_COLOURS[bar.tone] }} />
            </div>
            <b>{bar.value}</b>
          </div>
        ))}
      {figure.kind === "versus" && (
        <div className="versus">
          {figure.boxes.map((box, index) => (
            <div key={index}>
              <span>{box.top}</span>
              <b className={box.value.length > 22 ? "words" : undefined}>{box.value}</b>
              <span>{box.bottom}</span>
            </div>
          ))}
        </div>
      )}
    </figure>
  );
}
