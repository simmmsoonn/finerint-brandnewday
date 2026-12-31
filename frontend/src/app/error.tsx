"use client";
import Link from "next/link";
import { Logo, RingDuck } from "@/components/icons";
import "@/styles/state.css";

/** Shown if a screen breaks. It never shows the error itself, which could hold text from a report. */
export default function ScreenError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="pg-state">
      <div className="app">
        <header className="top">
          <Link className="brand" href="/">
            <Logo />
            Fine Print
          </Link>
        </header>
        <main className="state">
          <section className="scard" role="alert">
            <RingDuck />
            <h1>Something went wrong</h1>
            <p className="lead">This page stopped working. Your cases are safe.</p>
            <div className="sbtns">
              <button className="btn main" type="button" onClick={reset}>
                Try again
              </button>
              <Link className="btn" href="/">
                Back to my cases
              </Link>
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
