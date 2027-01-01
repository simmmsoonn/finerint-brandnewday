"use client";
import { useEffect, useMemo, useState } from "react";
import { messageOf } from "@/api/client";
import { useCompanyLookup } from "@/api/hooks";
import type { CompanyMatch } from "@/api/types";
import { shownCode } from "@/lib/company";
import { shortName } from "@/lib/words";
import { clearMatch, plainCode, type Chosen } from "./form";

const WAIT = 600;
export type CompanyStatus = "empty" | "looking" | "found" | "choose" | "none" | "manual";

function useSettled(value: string): string {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), WAIT);
    return () => clearTimeout(timer);
  }, [value]);
  return settled;
}

/** The company search: the person types a name or a stock code, and the public records say which company that is. */
export function useCompany() {
  const [by, setBy] = useState<"name" | "code">("name"); // Which field was typed in last
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [chosen, setChosen] = useState<CompanyMatch | null>(null);
  const [refused, setRefused] = useState<string[]>([]);
  const [asTyped, setAsTyped] = useState(false);

  const words = by === "name" ? name.trim() : plainCode(code);
  const ready = by === "name" ? words.length >= 2 : /\d/.test(words);
  const typed = `${by}:${words}`;
  const settled = useSettled(typed);
  const search = useMemo(() => (ready && settled === typed ? (by === "name" ? { name: words } : { stock_code: words }) : null), [ready, settled, typed, by, words]);
  const lookup = useCompanyLookup(search);

  const keyOf = (match: CompanyMatch) => `${match.company.legal_name}|${match.company.stock_code ?? ""}`;
  const matches = (search && lookup.data ? lookup.data.matches : []).filter((match) => !refused.includes(keyOf(match)));
  const likely = refused.length ? null : clearMatch(matches, by === "name" ? words : "");
  // A stock code says which company it is. A name is only likely, so the person confirms it, unless we can't research that company anyway
  const match = chosen ?? (by === "code" || likely?.in_scope === false ? likely : null);

  let status: CompanyStatus;
  if (asTyped) status = "manual";
  else if (match) status = "found";
  else if (!ready) status = by === "code" && name.trim() ? "none" : "empty";
  else if (!search || lookup.isFetching) status = "looking";
  else status = matches.length > 0 ? "choose" : "none";

  const start = (field: "name" | "code") => {
    setBy(field);
    setChosen(null);
    setRefused([]);
    setAsTyped(false);
  };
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
    problem: status !== "none" || !search ? null : lookup.error ? messageOf(lookup.error) : (lookup.data?.problem ?? null),
    name: match && !asTyped && (chosen || by === "code") ? shortName(match.company.legal_name) : name,
    code: by === "code" && !chosen ? code : asTyped ? "" : foundCode,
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
    choose: setChosen,
    /** "Not this one?" offers the other matches. When none is left, the typed name can be used. */
    refuse: (which: CompanyMatch[]) => {
      setRefused((old) => [...old, ...which.map(keyOf)]);
      setChosen(null);
    },
    useAsTyped: () => setAsTyped(true),
    change: () => {
      setAsTyped(false);
      setRefused((lookup.data?.matches ?? []).map(keyOf));
    },
    again: () => void lookup.refetch(),
  };
}
export type CompanySearch = ReturnType<typeof useCompany>;
