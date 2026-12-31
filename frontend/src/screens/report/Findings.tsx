import { useMemo } from "react";
import type { Fact } from "@/api/types";
import { itemName } from "@/lib/figures";
import { amount, cardCounts, cardsOf, period, type Card } from "@/lib/report";
import { Figure } from "./Figures";
import { Cite, Tag, useData } from "./parts";

export function Findings() {
  const { view, facts } = useData();
  const { cards, small } = useMemo(() => cardsOf(view, facts), [view, facts]);
  if (!cards.length && !small.length) return view.verdict ? <section id="found"><h2>What we found</h2><p className="hint">No warning was found in the stored sources.</p></section> : null;
  return (
    <section id="found">
      <div className="row" style={{ marginBottom: 10 }}>
        <h2 className="grow">What we found</h2>
        {cardCounts(cards).map((count) => (
          <Tag key={count.word} {...count} />
        ))}
      </div>
      <ul className="fgrid">
        {cards.map((card) => (
          <FindingCard key={card.id} card={card} />
        ))}
      </ul>
      {small.length > 0 && (
        <details className="quiet" id="small">
          <summary>Smaller points that don&apos;t change the decision ({small.length})</summary>
          <ul className="bul">
            {small.map((card) => (
              <li key={card.id}>{[card.title, card.text].filter(Boolean).join(". ")}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

function FindingCard({ card }: { card: Card }) {
  return (
    <li className="fcard">
      <header>
        <Tag word={card.word} tone={card.tone} />
        <h3>{card.title}</h3>
        {card.text && <p>{card.text}</p>}
      </header>
      {(card.figure || card.evidence.length > 0) && (
        <div className="fbody">
          {card.figure && <Figure figure={card.figure} />}
          {card.evidence.length > 0 && <Evidence card={card} />}
        </div>
      )}
      {card.notes.length > 0 && (
        <div className="then">
          {card.notes.map((note) => (
            <p key={note.lead}>
              <b>{note.lead}</b> {note.text}
            </p>
          ))}
        </div>
      )}
    </li>
  );
}

const FIRST = 4;
function Evidence({ card }: { card: Card }) {
  const { evidence } = card;
  const twice = (fact: Fact) => evidence.some((other) => other !== fact && other.item === fact.item);
  const rows = (some: Fact[]) => (
    <dl className="evid">
      {some.map((fact) => (
        <div key={fact.id} className={fact.value == null ? "words" : undefined}>
          <dt>
            {itemName(fact.item)}
            {twice(fact) && period(fact) && <small>, {period(fact)}</small>}
          </dt>
          <dd>{fact.value == null ? amount(fact) : <mark>{amount(fact)}</mark>}</dd>
          <dd>
            <Cite fact={fact} ratio={card.ratio} />
          </dd>
        </div>
      ))}
    </dl>
  );
  return (
    <div>
      <h4>Evidence</h4>
      {rows(evidence.slice(0, FIRST))}
      {evidence.length > FIRST && (
        <details className="quiet" id={`evidence-${card.id}`}>
          <summary>{evidence.length - FIRST} more</summary>
          {rows(evidence.slice(FIRST))}
        </details>
      )}
    </div>
  );
}
