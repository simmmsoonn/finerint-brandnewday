"use client";
import { useEffect, useId } from "react";
import { PriceFields } from "@/components/PriceFields";
import { listingCurrency, type Price } from "@/lib/price";

export function PriceZone({ price, setPrice, code, asOf, today, checked }: { price: Price; setPrice: (price: Price) => void; code: string; asOf: string; today: string; checked: boolean }) {
  const id = useId();
  const usual = listingCurrency(code);
  // The currency follows the listing until a price was typed
  useEffect(() => {
    if (!price.amount && price.currency !== usual) setPrice({ ...price, currency: usual });
  }, [price, setPrice, usual]);
  return (
    <section className="zone" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>The share price</h2>
      <PriceFields price={price} setPrice={setPrice} code={code} asOf={asOf} checked={checked} past={asOf < today} />
      {!price.amount && <p className="hint">Without a price we can&apos;t work out a return or a target price, so the result can&apos;t be Buy. You can also add it on the next page.</p>}
    </section>
  );
}
