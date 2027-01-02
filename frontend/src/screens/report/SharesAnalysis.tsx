import { useMemo } from "react";
import { money, percentText, rangeOf, valuationOf } from "@/lib/report";
import { Cite, RatioCite, useData } from "./parts";

const METHODS: Record<string, string> = { "Discounted cash flow": "the cash the company should earn over 10 years, in today's money", "Peer multiples": "the prices of similar companies", "User target prices": "your own target prices", "Fair price-to-book": "a fair price for the company's book value", "Peer price-to-book": "the book value that similar companies trade at" };

/** How the shares were valued: each case on one bar, with today's price. */
export function ShareValue() {
  const { view } = useData();
  const value = useMemo(() => valuationOf(view), [view]);
  const range = value && rangeOf(value.points.map((point) => point.value), value.price);
  if (!value || !range || !value.points.length) return null;
  const cash = (text: string) => money(text, value.currency);
  const [red, green] = ["#eda9a2", "#bcdcc3"];
  const many = value.methods.length > 1;
  return (
    <section id="value">
      <h2>How we valued it</h2>
      <p className="sect-note">
        {many ? `${value.methods.length} methods` : "One method"}: {value.methods.map((method) => METHODS[method] ?? method.toLowerCase()).join(", and ")}.{value.points.length === 3 && " We tried three cases."} {value.value && <RatioCite ratio={value.value} />}
      </p>
      <div
        className="vrange"
        role="img"
        aria-label={`${value.points.map((point) => `${point.label} ${cash(point.value)}`).join(", ")} a share.${value.price ? ` Today's price is ${cash(value.price)}.` : ""}`}
        style={{ background: range.price == null ? green : `linear-gradient(90deg,${red} 0 ${range.price}%,${green} ${range.price}% 100%)` }}
      >
        {range.price != null && <i className="pm" style={{ left: `${range.price}%` }} />}
        {range.marks.map((mark, index) => (
          <i key={index} style={{ left: `${mark}%` }} />
        ))}
        {value.points.map((point, index) => {
          const at = range.labels[index]!;
          return (
            <span key={point.label} className={at > 88 ? "end" : at < 12 ? "start" : undefined} style={{ left: `${at > 88 ? 100 : at < 12 ? 0 : at}%` }}>
              {point.label}
              <b>{cash(point.value)}</b>
            </span>
          );
        })}
        {range.price != null && value.price && (
          <span className={`pr${range.price > 82 ? " end" : range.price < 18 ? " start" : ""}`} style={{ left: `${range.price}%` }}>
            Today&apos;s price<b>{cash(value.price)}</b>
          </span>
        )}
      </div>
      {view.price_note?.map((text) => (
        <p className="hint" key={text}>
          {text}
        </p>
      ))}
      {view.valuation?.explained?.map((text) => (
        <p className="hint" key={text}>
          {text}.
        </p>
      ))}
      {value.tiles.length > 0 && (
        <dl className="vfacts">
          {value.tiles.map((tile) => (
            <div key={tile.label}>
              <dt>{tile.label}</dt>
              <dd>
                {tile.value}
                <small>{tile.note}</small>
              </dd>
            </div>
          ))}
        </dl>
      )}
      {view.valuation?.yearly?.map((table) => (
        <div key={table.method} className="yearly">
          <h3>
            What the return could mean each year{view.valuation!.yearly!.length > 1 && `: ${table.method.toLowerCase()}`}
          </h3>
          <div className="scroll">
            <table className="t">
              <thead>
                <tr>
                  <th scope="col">Case</th>
                  <th scope="col">Value today</th>
                  <th scope="col">Worth more than the price?</th>
                  <th scope="col">Yearly return</th>
                  <th scope="col">Year 1</th>
                  <th scope="col">Year 2</th>
                  <th scope="col">Year 3</th>
                </tr>
              </thead>
              <tbody>
                {table.rows.map((row) => (
                  <tr key={row.case}>
                    <th scope="row">{{ bear: "Bear", base: "Middle", bull: "Bull" }[row.case]}</th>
                    <td>{cash(row.value)}</td>
                    <td>{row.worth_more}</td>
                    <td>{percentText(row.yearly_return)}</td>
                    {row.years.map((amount, year) => (
                      <td key={year}>{cash(amount)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="hint">An illustration based on our assumptions, not a forecast. It is one average yearly return, and includes dividends.</p>
        </div>
      ))}
      {(value.notes.length > 0 || value.priceFact) && (
        <details className="quiet" id="value-notes">
          <summary>What this value assumes</summary>
          <ul className="bul">
            {value.priceFact && (
              <li>
                Today&apos;s price comes from <Cite fact={value.priceFact} />
              </li>
            )}
            {value.notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
