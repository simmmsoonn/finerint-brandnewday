"use client";
import Link from "next/link";
import type { Case } from "@/api/types";
import { DetectiveDuck } from "@/components/icons";
import { Shell } from "@/components/Shell";
import { exchangesOf, placeName } from "@/lib/company";

export function NotHongKong({ current }: { current: Case }) {
  const { company } = current;
  const known: [string, string | null][] = [
    ["Company we found", company.legal_name],
    ["Registered in", placeName(company.place_of_registration)],
    ["Listed on", exchangesOf(company)],
  ];
  return (
    <Shell page="state" current={current}>
      <main className="state">
        <section className="scard">
          <DetectiveDuck />
          <h1>We can only check Hong Kong companies</h1>
          <p className="lead">{company.legal_name} isn&apos;t listed on HKEX and isn&apos;t registered in Hong Kong.</p>
          <dl className="checked">
            {known.map(
              ([name, value]) =>
                value && (
                  <div key={name}>
                    <dt>{name}</dt>
                    <dd>{value}</dd>
                  </div>
                ),
            )}
          </dl>
          <div className="sbtns">
            <Link className="btn main" href="/cases/new">
              Start a new case
            </Link>
            <Link className="btn" href="/">
              Back to my cases
            </Link>
          </div>
          <p className="hint">Wrong company? Start a new case with its Hong Kong stock code.</p>
        </section>
      </main>
    </Shell>
  );
}
