/** The user's own files: what they can be, what the backend accepts, and the form it wants. */
import type { Goal } from "@/api/types";

export type FileType = { value: string; label: string };

/** The backend sets how far a file is trusted from its type, so audited and unaudited accounts are separate choices. */
export const FILE_TYPES: Record<Goal, FileType[]> = {
  lender: [
    { value: "annual_report", label: "Annual report" },
    { value: "interim_results", label: "Interim report" },
    { value: "audited_accounts", label: "Audited accounts" },
    { value: "management_accounts", label: "Unaudited accounts" },
    { value: "bank_statements", label: "Bank statements" },
    { value: "loan_application", label: "Loan application" },
    { value: "loan_agreement", label: "Existing loan agreement" },
    { value: "credit_report", label: "Credit report" },
    { value: "other", label: "Other" },
  ],
  equity: [
    { value: "annual_report", label: "Annual report" },
    { value: "interim_results", label: "Interim report" },
    { value: "results_announcement", label: "Results announcement" },
    { value: "broker_research", label: "Broker research" },
    { value: "other", label: "Other" },
  ],
  startup: [
    { value: "pitch_deck", label: "Pitch deck" },
    { value: "audited_accounts", label: "Audited accounts" },
    { value: "management_accounts", label: "Unaudited accounts" },
    { value: "forecast", label: "Financial model" },
    { value: "business_plan", label: "Business plan" },
    { value: "bank_statements", label: "Bank statements" },
    { value: "other", label: "Other" },
  ],
};

/** For the file chooser's "accept". */
export const FILE_ENDINGS = ".pdf,.docx,.xlsx,.pptx";
const LIMIT_MB = 50;
const NEWER: Record<string, string> = { doc: "docx", xls: "xlsx", ppt: "pptx" };

/** Why this file can't be used, in plain words. Null if it can. */
export function checkFile(file: Pick<File, "name" | "size">): string | null {
  const ending = /\.([^.]+)$/.exec(file.name)?.[1]?.toLowerCase() ?? "";
  if (NEWER[ending]) return `Old Office files can't be read. Save it as .${NEWER[ending]}, then add it again.`;
  if (!FILE_ENDINGS.split(",").includes(`.${ending}`)) return "Only PDF, Word, Excel and PowerPoint files can be read.";
  if (file.size === 0) return "This file is empty.";
  if (file.size > LIMIT_MB * 1024 * 1024) return `This file is larger than ${LIMIT_MB} MB.`;
  return null;
}

const HINTS: [RegExp, string][] = [
  [/pitch|\bdeck\b/, "pitch_deck"],
  [/loan application|application form/, "loan_application"],
  [/bank statement/, "bank_statements"],
  [/annual report|\bar ?20\d\d\b/, "annual_report"],
  [/interim|half[- ]year/, "interim_results"],
  [/results announcement/, "results_announcement"],
  [/unaudited|management accounts/, "management_accounts"],
  [/audited|financial statements/, "audited_accounts"],
  [/forecast|projection|financial model/, "forecast"],
  [/business plan/, "business_plan"],
];

/** The type that a file's name suggests, or "" if the person has to say. */
export function guessType(goal: Goal, name: string): string {
  const words = name.toLowerCase().replace(/[_.]+/g, " ");
  const type = HINTS.find(([pattern]) => pattern.test(words))?.[1];
  return FILE_TYPES[goal].some((item) => item.value === type) ? type! : "";
}

/** The form for POST /api/cases/{id}/documents. */
export function uploadForm(file: File, type: string, publishedOn?: string | null): FormData {
  const form = new FormData();
  form.set("file", file, file.name);
  form.set("document_type", type);
  if (publishedOn) form.set("published_on", publishedOn);
  return form;
}
