import { useEffect, useState } from "react";

const DEEP = 0.7; // How far down the page the button appears: 0 is the top, 1 the end

/** Appears once a person is deep in a long report, and scrolls back up. */
export function BackToTop() {
  const [deep, setDeep] = useState(false);
  useEffect(() => {
    const look = () => {
      const hidden = document.documentElement.scrollHeight - window.innerHeight;
      setDeep(hidden > window.innerHeight / 2 && window.scrollY >= hidden * DEEP);
    };
    look();
    const grows = new ResizeObserver(look); // Another tab, or a part that was opened
    grows.observe(document.body);
    window.addEventListener("scroll", look, { passive: true });
    window.addEventListener("resize", look);
    return () => {
      grows.disconnect();
      window.removeEventListener("scroll", look);
      window.removeEventListener("resize", look);
    };
  }, []);
  const up = () => {
    document.querySelector<HTMLElement>("[role=tab][aria-selected=true]")?.focus({ preventScroll: true }); // The button disappears, so the keyboard's place moves up too
    window.scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  return (
    <button className="totop" type="button" aria-label="Back to the top" hidden={!deep} onClick={up}>
      <svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M8 13.5v-11M3.5 7L8 2.500 12.500 7" />
      </svg>
    </button>
  );
}
