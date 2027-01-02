import type { Case } from "@/api/types";
import { Block, Lines, Times, Waiting, Words } from "@/components/Skeleton";
import { nameAndCode } from "@/lib/company";
import "@/styles/plan.css";

/** The plan. Before its approval each question also has two buttons. */
export function PlanSkeleton({ current }: { current?: Case }) {
  const open = current?.stage === "awaiting_approval";
  return (
    <main className="home stack" aria-busy>
      <div className="row">
        <div className="grow">
          <h1>{open ? "Approve the plan" : current ? "The plan" : <Words w={230} />}</h1>
          <p className="hint" style={{ marginTop: 8, fontSize: 16 }}>
            {current ? (
              <>
                For <b>{nameAndCode(current.company)}</b>. <Words w="min(250px,60vw)" />
              </>
            ) : (
              <Words w="min(420px,74vw)" />
            )}
          </p>
        </div>
        <Block w={160} h={44} />
      </div>
      {open && !current.company.confirmed_by_user && (
        <div className="msg">
          <div className="grow">
            <p>
              <Words w="min(300px,66vw)" />
            </p>
            <p>
              <Words w={220} />
            </p>
          </div>
          <Block w={120} h={40} />
          <Block w={120} h={40} />
        </div>
      )}
      <div className="split">
        <div className="stack" style={{ gap: 12 }}>
          <section className="panel stack">
            <h2>What we assumed</h2>
            <ul className="bul">
              <li>
                <Lines w={["96%", "70%"]} />
              </li>
              <li>
                <Lines w={["90%", "100%", "45%"]} />
              </li>
              <li>
                <Lines w={["98%", "60%"]} />
              </li>
            </ul>
          </section>
          <section className="panel stack">
            <h2>Your files</h2>
            <FilesWaiting />
          </section>
        </div>
        <section className="panel">
          <div className="row" style={{ marginBottom: 12 }}>
            <h2 className="grow">
              <Words w={210} />
            </h2>
            {open && <Block w={142} h={44} />}
          </div>
          <div className="scroll">
            <table className="t">
              <thead>
                <tr>
                  <th style={{ width: open ? "46%" : "64%" }}>Question</th>
                  <th style={{ width: open ? "13%" : "16%" }}>Researcher</th>
                  <th style={{ width: open ? "17%" : "20%" }}>Required for answer</th>
                  {open && <th style={{ width: "24%" }} />}
                </tr>
              </thead>
              <tbody>
                <Times n={8}>
                  {(index) => (
                    <tr key={index}>
                      <th>
                        <Lines w={index % 3 === 1 ? ["82%"] : ["96%", ["52%", "0%", "68%"][index % 3]!]} />
                      </th>
                      <td>
                        <Words w={62} />
                      </td>
                      <td>
                        <Words w={74} />
                      </td>
                      {open && (
                        <td>
                          <div className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
                            <Block w={52} h={44} />
                            <Block w={78} h={44} />
                          </div>
                        </td>
                      )}
                    </tr>
                  )}
                </Times>
              </tbody>
            </table>
          </div>
        </section>
      </div>
      <Waiting words="Opening the plan…" />
    </main>
  );
}

/** The person's own files, on the plan. */
export const FilesWaiting = () => (
  <ul className="frows" aria-busy>
    <Times n={2}>
      {(index) => (
        <li className="frow" key={index} style={{ minHeight: 56 }}>
          <Block w={29} h={36} />
          <span className="fname">
            <Words w={["78%", "58%"][index]!} />
          </span>
        </li>
      )}
    </Times>
  </ul>
);
