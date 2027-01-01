"use client";
import { useEffect, useMemo, useState } from "react";
import { messageOf } from "@/api/client";
import { useCompanyConfirmation, useCompanyLookup, useCompanySuggestions } from "@/api/hooks";
import type { CompanyMatch } from "@/api/types";
import { shownCode } from "@/lib/company";
import { shortName } from "@/lib/words";
import { clearMatch, plainCode, type Chosen } from "./form";

const WAIT = 600; // Before the public records are asked
const SHORT_WAIT = 120; // Before the list on our own server is
export type CompanyStatus = "empty" | "looking" | "checking" | "found" | "choose" | "none" | "manual";

function useSettled(value: string, wait = WAIT): string {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), wait);
    return () => clearTimeout(timer);
  }, [value, wait]);
  return settled;
}

/**
 * The company search, in two steps. While the person types a name, listed companies come from a list on our server, at once. The company they choose is then
 * confirmed: OpenFIGI gives its stock code, and the public records the rest. Companies that aren't listed are only in the public records, which are slow. They are
 * searched if the list has nothing, if the person asks, or for a start-up (`listed` is false).
 */
export function useCompany(listed: boolean) {
  const [by, setBy] = useState<"name" | "code">("name"); // Which field was typed in last
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [chosen, setChosen] = useState<CompanyMatch | null>(null);
  const [refused, setRefused] = useState<string[]>([]);
  const [asTyped, setAsTyped] = useState(false);
  const [picked, setPicked] = useState<CompanyMatch | null>(null); // From the list, and not confirmed yet
  const [wide, setWide] = useState(false); // "Not in this list?"

  const words = by === "name" ? name.trim() : plainCode(code);
  const ready = by === "name" ? words.length >= 2 : /\d/.test(words);
  const typed = `${by}:${words}`;
  const settled = useSettled(typed);
  const quick = useSettled(typed, SHORT_WAIT);

  const keyOf = (match: CompanyMatch) => match.company.stock_code ?? match.company.legal_name;
  const notRefused = (match: CompanyMatch) => !refused.includes(keyOf(match));
  const fromList = listed && by === "name" && ready && !wide;
  const suggested = useCompanySuggestions(fromList && quick.startsWith("name:") && quick.length > 6 ? quick.slice(5) : null);
  const fresh = quick === typed && !suggested.isPlaceholderData;
  // Until the answer for these words is here, the old suggestions stay only if they still fit
  const suggestions = (fromList && suggested.data ? suggested.data.matches : []).filter((match) => notRefused(match) && (fresh || match.company.legal_name.toLowerCase().includes(words.toLowerCase())));
  const nothingListed = fresh && (suggested.isError || (suggested.data !== undefined && suggestions.length === 0));

  const searching = ready && settled === typed && (!fromList || nothingListed);
  const search = useMemo(() => (searching ? (by === "name" ? { name: words } : { stock_code: words }) : null), [searching, by, words]);
  const lookup = useCompanyLookup(search);
  const records = (search && lookup.data ? lookup.data.matches : []).filter(notRefused);
  const offered = suggestions.length > 0;
  const matches = offered ? suggestions : records;
  const likely = refused.length || offered ? null : clearMatch(matches, by === "name" ? words : "");

  const confirmation = useCompanyConfirmation(picked?.company.stock_code ?? null);
  const confirmed = picked ? (confirmation.data?.matches[0] ?? null) : null;
  // A stock code says which company it is. A name is only likely, so the person confirms it, unless we can't research that company anyway
  const match = chosen ?? confirmed ?? (!picked && (by === "code" || likely?.in_scope === false) ? likely : null);

  let status: CompanyStatus;
  if (asTyped) status = "manual";
  else if (match) status = "found";
  else if (picked) status = confirmation.isFetching ? "checking" : "none";
  else if (!ready) status = by === "code" && name.trim() ? "none" : "empty";
  else if (offered) status = "choose";
  else if (!search || lookup.isFetching) status = "looking";
  else status = matches.length > 0 ? "choose" : "none";

  const start = (field: "name" | "code") => {
    setBy(field);
    setChosen(null);
    setPicked(null);
    setRefused([]);
    setAsTyped(false);
    setWide(false);
  };
  const current = match ?? picked;
  const asked = picked ? confirmation : lookup;
  const foundCode = shownCode(match?.company.stock_code);
  const value: Chosen | null = asTyped ? { typedName: name, typedCode: by === "code" ? code : "" } : match ? { match } : null;
  return {
    status,
    match: asTyped ? null : match,
    /** What the person can choose from: only the likely one, if there is one. */
    matches: likely ? [likely] : matches,
    value,
    /** The records say it is neither listed nor registered in Hong Kong. */
    outside: !asTyped && match?.in_scope === false,
    problem: status !== "none" || (!search && !picked) ? null : asked.error ? messageOf(asked.error) : (asked.data?.problem ?? null),
    /** These are suggestions from the list, so the person can also ask for companies that aren't in it. */
    fromList: offered,
    name: current && !asTyped && (chosen || picked || by === "code") ? shortName(current.company.legal_name) : name,
    // The list has the chosen company's code already. It shows at once, and counts when OpenFIGI has confirmed it
    code: by === "code" && !chosen ? code : asTyped || status === "none" ? "" : shownCode(current?.company.stock_code),
    foundCode: asTyped ? "" : foundCode,
    typedName: name.trim(),
    /** The records answered, and had nothing under this name. */
    nothing: lookup.data?.matches.length === 0 && !lookup.data.problem,
    typeName: (text: string) => {
      start("name");
      setName(text);
      setCode("");
    },
    typeCode: (text: string) => {
      start("code");
      setCode(text);
    },
    /** Leaving the field completes a typed "700" to "0700". While somebody types, it stays as it is. */
    leaveCode: () => {
      if (by === "code" && match && foundCode) setCode(foundCode);
    },
    choose: (item: CompanyMatch) => (offered && item.company.stock_code ? setPicked(item) : setChosen(item)),
    searchWider: () => setWide(true),
    /** "Not this one?" offers the other matches. When none is left, the typed name can be used. */
    refuse: (which: CompanyMatch[]) => {
      setRefused((old) => [...old, ...which.map(keyOf)]);
      setChosen(null);
      setPicked(null);
    },
    useAsTyped: () => setAsTyped(true),
    change: () => {
      setAsTyped(false);
      setRefused((lookup.data?.matches ?? []).map(keyOf));
    },
    again: () => void asked.refetch(),
  };
}
export type CompanySearch = ReturnType<typeof useCompany>;
