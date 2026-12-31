"use client";
import Link from "next/link";
import { createContext, useContext, type ComponentProps } from "react";
import Markdown, { type Components, type ExtraProps } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage } from "@/api/types";
import { Bars } from "./Bars";

type Part = NonNullable<ExtraProps["node"]>;
type Child = Part["children"][number];

const Sources = createContext<{ caseId: string; sources: ChatMessage["sources"] }>({ caseId: "", sources: [] });

const textOf = (part: Child | undefined): string => (part?.type === "text" ? part.value : part?.type === "element" ? part.children.map(textOf).join("") : "");
const isLink = (part: Child) => part.type === "element" && part.tagName === "a";
/** The last line of an answer, which holds nothing but its sources. */
const onlySources = (part?: Part) => Boolean(part?.children.some(isLink)) && part!.children.every((child) => isLink(child) || textOf(child).trim() === "");

/** A small grey label that opens the source. A link that isn't one of the answer's own sources becomes plain words. */
function Source({ href = "", children }: ComponentProps<"a">) {
  const { caseId, sources = [] } = useContext(Sources);
  const source = sources.find((item) => `source:${item.fact_id}` === href);
  if (!source) return <>{children}</>;
  return (
    <Link className="cite" href={`/cases/${caseId}/source/${source.page_id}?fact=${encodeURIComponent(source.fact_id)}`} title={`Open ${source.label}`}>
      {children}
    </Link>
  );
}

const Heading = ({ children }: { children?: React.ReactNode }) => <h3>{children}</h3>;

const LOOKS: Components = {
  a: Source,
  p: ({ node, children }) => <p className={onlySources(node) ? "mcites" : undefined}>{children}</p>,
  ul: ({ children }) => <ul className="bul">{children}</ul>,
  ol: ({ children, start }) => (
    <ol className="nums" start={start}>
      {children}
    </ol>
  ),
  table: ({ children }) => (
    <div className="scroll">
      <table className="t">{children}</table>
    </div>
  ),
  h1: Heading,
  h2: Heading,
  h3: Heading,
  code: ({ children }) => <>{children}</>,
  pre: ({ node }) => {
    const code = node?.children[0];
    const names = code?.type === "element" ? code.properties.className : null;
    const text = textOf(code);
    return Array.isArray(names) && names.includes("language-bars") ? <Bars text={text} /> : <p>{text}</p>;
  },
};
/** Section 3 of CHATBOT_RESPONSE_GUIDE.md. Anything else loses its tag and keeps its words. */
const ALLOWED = ["p", "strong", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td", "h1", "h2", "h3", "a", "pre", "code"];
const PLUGINS = [remarkGfm];
/** react-markdown removes every protocol it doesn't know. Here "source:" is the only one that stays. */
const onlySource = (url: string) => (url.startsWith("source:") ? decodeURI(url) : "");

export const Answer = ({ caseId, message }: { caseId: string; message: Pick<ChatMessage, "text" | "sources"> }) => (
  <Sources value={{ caseId, sources: message.sources }}>
    <Markdown remarkPlugins={PLUGINS} components={LOOKS} allowedElements={ALLOWED} unwrapDisallowed skipHtml urlTransform={onlySource}>
      {message.text}
    </Markdown>
  </Sources>
);
