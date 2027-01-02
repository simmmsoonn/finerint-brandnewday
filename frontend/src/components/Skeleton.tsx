"use client";
/** The pieces that skeletons are made of. A skeleton is the real screen's own layout, with a bone for each thing that has to come from the server. Words that never change stand there from the start. */
import { useLayoutEffect, useRef, type ReactNode } from "react";
import "@/styles/skeleton.css";

type Size = number | string;

/** Stands for words. It sits in the line of its parent, so a heading or a paragraph is as high as it will be. */
export const Words = ({ w }: { w: Size }) => <i className="bone" style={{ width: w }} aria-hidden />;

/** Several lines of text, one width for each. */
export const Lines = ({ w }: { w: Size[] }) =>
  w.map((width, index) => (
    <span className="bline" key={index}>
      <Words w={width} />
    </span>
  ));

/** Stands for a button, a field or a picture. */
export const Block = ({ w = "100%", h, look = "" }: { w?: Size; h: Size; look?: "pill" | "round" | "" }) => <i className={`bone block ${look}`} style={{ width: w, height: h }} aria-hidden />;

/** The same thing a few times. */
export const Times = ({ n, children }: { n: number; children: (index: number) => ReactNode }) => Array.from({ length: n }, (_, index) => children(index));

/** When a skeleton last went away. The next one right after it stands there at once, because fading in again would blink. */
let lastGone = -1_000;

/** Says what is being waited for. Only a screen reader needs the words, and they come last so that they never change the layout. */
export function Waiting({ words }: { words: string }) {
  const place = useRef<HTMLParagraphElement>(null);
  useLayoutEffect(() => {
    if (performance.now() - lastGone < 300) place.current!.closest(".app")!.classList.add("again");
    return () => void (lastGone = performance.now());
  }, []);
  return (
    <p className="sr" role="status" ref={place}>
      {words}
    </p>
  );
}
