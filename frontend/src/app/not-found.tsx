import type { Metadata } from "next";
import Link from "next/link";
import { DetectiveDuck, Logo } from "@/components/icons";
import "@/styles/state.css";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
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
          <section className="scard">
            <DetectiveDuck />
            <h1>We looked, but this page isn&apos;t here</h1>
            <p className="lead">The address may be wrong, or the page was moved.</p>
            <div className="sbtns">
              <Link className="btn main" href="/">
                Go to my cases
              </Link>
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
