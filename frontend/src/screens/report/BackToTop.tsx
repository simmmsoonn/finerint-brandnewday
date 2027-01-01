import { useEffect, useState } from "react";

const DEEP = 0.7; // How far down the page the button appears: 0 is the top, 1 the end

/** The middle panel scrolls by itself. On a small screen the page does. */
const scrollers = () => [document.querySelector(".work>article"), document.documentElement].filter((item) => item !== null);

/** Appears once a person is deep in a long report, and scrolls back up. */
export function BackToTop() {
  const [deep, setDeep] = useState(false);
  useEffect(() => {
    const look = () => {
      setDeep(
        scrollers().some(({ scrollHeight, clientHeight, scrollTop }) => {
          const hidden = scrollHeight - clientHeight;
          return hidden > clientHeight / 2 && scrollTop >= hidden * DEEP;
        }),
      );
    };
    look();
    const grows = new ResizeObserver(look); // Another tab, or a part that was opened
    for (const item of [document.body, ...document.querySelectorAll(".work>article>*")]) grows.observe(item);
    window.addEventListener("scroll", look, { passive: true, capture: true }); // A panel's scrolling doesn't bubble
    window.addEventListener("resize", look);
    return () => {
      grows.disconnect();
      window.removeEventListener("scroll", look, { capture: true });
      window.removeEventListener("resize", look);
    };
  }, []);
  const up = () => {
    document.querySelector<HTMLElement>("[role=tab][aria-selected=true]")?.focus({ preventScroll: true }); // The button disappears, so the keyboard's place moves up too
    for (const item of scrollers()) item.scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  return (
    <button className="totop" type="button" aria-label="Back to the top" hidden={!deep} onClick={up}>
      <svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M8 13.5v-11M3.5 7L8 2.500 12.500 7" />
      </svg>
    </button>
  );
}
