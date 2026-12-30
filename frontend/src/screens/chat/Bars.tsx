import { barLines, parseBars, type BarLevel } from "@/lib/bars";

const COLOURS: Record<BarLevel, string> = { healthy: "#22633d", warning: "#d9861e", high: "#a3161b", none: "#8a8575" };
const WORDS: Record<BarLevel, string> = { healthy: ", level Healthy", warning: ", level Warning", high: ", level High", none: "" };

/** Two to four figures side by side. A block that can't be drawn is shown as a list. */
export function Bars({ text }: { text: string }) {
  const bars = parseBars(text);
  if (!bars)
    return (
      <ul className="bul">
        {barLines(text).map((line, index) => (
          <li key={index}>{line}</li>
        ))}
      </ul>
    );
  return (
    <div className="mbars">
      {bars.map((bar, index) => (
        <div className="mb" key={index}>
          <span>{bar.label}</span>
          <b>
            {bar.value}
            <span className="sr">{WORDS[bar.level]}</span>
          </b>
          <svg viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden>
            <rect width="100" height="6" fill="#e6e5da" />
            <rect width={bar.width} height="6" fill={COLOURS[bar.level]} />
          </svg>
        </div>
      ))}
    </div>
  );
}
