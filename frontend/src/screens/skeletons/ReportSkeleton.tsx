import type { Goal } from "@/api/types";
import { Block, Lines, Times, Waiting, Words } from "@/components/Skeleton";
import "@/styles/chat.css";
import "@/styles/report.css";

/** The report: sources, the analysis or the chat, and the decision. A report about shares also has its valuation, and one about a start-up its claims. */
export const ReportSkeleton = ({ goal = "lender", chat = false }: { goal?: Goal; chat?: boolean }) => (
  <main className="work" aria-busy>
    <aside className="panel stack sources">
      <h2>Sources</h2>
      <section>
        <h3>
          <Words w={130} />
        </h3>
        <ul className="files">
          <Times n={7}>
            {(index) => (
              <li key={index}>
                <span className="file">
                  <Block w={29} h={36} />
                  <span>
                    <b>
                      <Words w={["84%", "66%", "92%", "58%"][index % 4]!} />
                    </b>
                    <small>
                      <Words w={["60%", "74%", "52%"][index % 3]!} />
                    </small>
                  </span>
                </span>
              </li>
            )}
          </Times>
        </ul>
      </section>
    </aside>
    <article className={chat ? "panel stack chatting" : "panel stack"}>
      <div className="tabs" aria-hidden>
        <button type="button" disabled aria-selected={!chat}>
          Analysis
        </button>
        <button type="button" disabled aria-selected={chat}>
          Chat
        </button>
      </div>
      {chat ? <ChatSkeleton /> : <AnalysisWaiting goal={goal} />}
    </article>
    <aside className="panel stack">
      <section className="stack" style={{ gap: 12 }}>
        <h2>Decision</h2>
        <dl className="facts dec">
          <div className="best">
            <dt>Best result allowed</dt>
            <dd>
              <Words w="82%" />
            </dd>
          </div>
          <div>
            <dt>Confidence</dt>
            <dd>
              <span className="conf">
                <Words w={48} />
              </span>
            </dd>
          </div>
          <div>
            <dt>Questions answered</dt>
            <dd>
              <Words w={42} />
            </dd>
          </div>
          <div>
            <dt>Report</dt>
            <dd className="version" style={{ padding: 0, border: 0, background: "none" }}>
              <Block h={34} />
            </dd>
          </div>
        </dl>
      </section>
      <Points w={130} rows={[["94%", "60%"], ["88%", "96%", "40%"]]} />
      <Points w={100} rows={[["90%", "52%"], ["70%"], ["96%", "66%"]]} />
      <div className="stack" style={{ gap: 8 }}>
        <Block h={56} />
        <p className="hint">The content is the same in every design.</p>
      </div>
      <Block h={44} />
      <Block h={44} />
    </aside>
    <Waiting words="Opening the report…" />
  </main>
);

const Points = ({ w, rows }: { w: number; rows: string[][] }) => (
  <section>
    <h3>
      <Words w={w} />
    </h3>
    <ul className="bul">
      {rows.map((row, index) => (
        <li key={index}>
          <Lines w={row} />
        </li>
      ))}
    </ul>
  </section>
);

const AnalysisWaiting = ({ goal }: { goal: Goal }) => (
  <div className="stack tight">
    <section className="verdict">
      <h1>
        <Words w="min(360px,80%)" />
      </h1>
      <p>
        <Lines w={["97%", "92%", "48%"]} />
      </p>
      <p>
        <Lines w={["94%", "98%", "36%"]} />
      </p>
    </section>
    <div className="tests">
      <Times n={2}>
        {(index) => (
          <section className="test" key={index}>
            <h3>
              <Words w={["66%", "74%"][index]!} />
            </h3>
            <p className="big">
              <span>
                <Words w={78} />
              </span>{" "}
              <Block w={56} h={24} />
            </p>
            <p className="hint">
              <Lines w={["94%", "58%"]} />
            </p>
          </section>
        )}
      </Times>
    </div>
    {goal === "equity" && (
      <section>
        <h2>How we valued it</h2>
        <p className="sect-note">
          <Words w="72%" />
        </p>
        <div className="vrange bone block" style={{ height: 18 }} />
        <dl className="vfacts">
          <Times n={3}>
            {(index) => (
              <div key={index}>
                <dt>
                  <Words w="60%" />
                </dt>
                <dd>
                  <Words w="46%" />
                  <small>
                    <Words w="84%" />
                  </small>
                </dd>
              </div>
            )}
          </Times>
        </dl>
      </section>
    )}
    {goal === "startup" && (
      <section>
        <div className="row" style={{ marginBottom: 10 }}>
          <h2 className="grow">What the pitch says</h2>
          <Times n={3}>{(index) => <Block key={index} w={[74, 92, 108][index]!} h={24} />}</Times>
        </div>
        <ul className="claims">
          <Times n={4}>
            {(index) => (
              <li key={index}>
                <Block w={86} h={24} />
                <b>
                  <Words w={["84%", "68%", "92%", "60%"][index]!} />
                </b>
                <Block w={52} h={20} />
                <p>
                  <Words w={["72%", "90%", "56%", "80%"][index]!} />
                </p>
              </li>
            )}
          </Times>
        </ul>
      </section>
    )}
    <section>
      <h2 style={{ marginBottom: 8 }}>Ratios</h2>
      <div className="scroll">
        <table className="t">
          <thead>
            <tr>
              <th style={{ width: "44%" }}>Ratio</th>
              <th style={{ width: "19%" }}>Result</th>
              <th style={{ width: "22%" }}>Level</th>
              <th style={{ width: "15%" }}>Source</th>
            </tr>
          </thead>
          <tbody>
            <Times n={7}>
              {(index) => (
                <tr key={index}>
                  <th>
                    <Words w={["72%", "58%", "80%", "64%"][index % 4]!} />
                    <small className="when">
                      <Words w={128} />
                    </small>
                  </th>
                  <td>
                    <Words w={48} />
                  </td>
                  <td>
                    <Block w={[62, 76, 50][index % 3]!} h={24} />
                  </td>
                  <td>
                    <Block w={36} h={20} />
                  </td>
                </tr>
              )}
            </Times>
          </tbody>
        </table>
      </div>
    </section>
  </div>
);

/** The chat, before it is known whether something was asked already. */
export const ChatSkeleton = () => (
  <section className="chat" aria-busy>
    <div className="land">
      <h1>
        <Lines w={[210, 230]} />
      </h1>
      <div className="cbox">
        <div style={{ minHeight: 60, fontSize: 17, lineHeight: 1.5 }}>
          <Words w={180} />
        </div>
        <div className="cbar">
          <Block w={44} h={44} />
        </div>
      </div>
    </div>
    <Waiting words="Opening the chat…" />
  </section>
);
