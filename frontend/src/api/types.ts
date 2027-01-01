/** Short names for the backend's formats. schema.d.ts is made by "npm run types", so never edit it by hand. */
import type { components } from "./schema";

type S = components["schemas"];
export type User = S["User"];
export type LoggedIn = S["LoggedIn"];
export type Case = S["CaseView"];
export type NewCase = S["NewCase"];
export type Company = S["Company"];
export type CompanyLookup = S["CompanyLookup"];
export type CompanyMatch = S["CompanyMatch"];
export type Plan = S["Plan"];
export type PlanEdit = S["PlanEdit"];
export type PlanQuestion = S["Question"];
export type SourceDocument = S["Document"];
export type PageView = S["PageView"];
export type ReportView = S["ReportView"];
export type Verdict = S["Verdict"];
export type Ratio = S["Ratio"];
export type Finding = S["Finding"];
export type Conflict = S["Conflict"];
export type Claim = S["Claim"];
export type Gap = S["Gap"];
export type Fact = S["FactView"];
export type Section = S["Section"];
export type Sentence = S["Sentence"];
export type Citation = S["Citation"];
export type LevelRule = S["LevelRule"];
export type ReportDocument = S["ReportDocument"];
export type Sheet = S["Sheet"];
export type Chart = S["Chart"];
export type Design = S["DesignView"];
export type MarketBoard = S["MarketBoard"];
export type MarketShare = S["MarketShare"];
export type FoundPrice = S["SharePriceView"];
export type ChatMessage = S["ChatMessage"];
export type ChatTurn = S["ChatTurn"];
export type ShareCount = S["ShareCount"];
export type Need = S["Need"];
export type UploadedDocument = S["UploadedDocument"];
export type UpdateForm = S["UpdateForm"];
export type UpdateRequest = S["Update"];
export type Goal = Case["goal"];
export type Stage = NonNullable<Case["stage"]>;

/** One line of the progress stream. OpenAPI doesn't describe streams, so this is written by hand. */
export type ProgressEvent = {
  time: string;
  stage: Stage;
  agent: "intake" | "supervisor" | "financial" | "legal" | "business" | "goal" | "cross_checker" | "calculator" | "decision" | "writer" | "citation_checker" | "system";
  message: string;
  event?: "started" | "finished" | null;
  round?: number;
  counts: Record<string, number>;
};
