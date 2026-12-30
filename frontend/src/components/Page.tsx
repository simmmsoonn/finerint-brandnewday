"use client";
import Link from "next/link";
import { messageOf } from "@/api/client";

/** For a screen that is still loading its first data. */
export const Loading = ({ words = "Loading…" }: { words?: string }) => (
  <main className="home">
    <p className="hint" role="status">
      {words}
    </p>
  </main>
);

/** For a screen whose data couldn't be loaded. */
export const Problem = ({ error, retry }: { error: unknown; retry?: () => void }) => (
  <main className="home stack">
    <h1>We couldn&apos;t open this</h1>
    <p role="alert">{messageOf(error)}</p>
    <div className="row">
      {retry && (
        <button className="btn main" type="button" onClick={retry}>
          Try again
        </button>
      )}
      <Link className="btn" href="/">
        Back to my cases
      </Link>
    </div>
  </main>
);

/** A short error beside the button that caused it. */
export const ErrorNote = ({ error }: { error: unknown }) => (error ? <p className="note" role="alert">{messageOf(error)}</p> : null);
