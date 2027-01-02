import { Block, Lines, Times, Waiting, Words } from "@/components/Skeleton";
import "@/styles/source.css";

const TEXT = [
  ["96%", "100%", "92%", "98%", "40%"],
  ["100%", "94%", "97%", "62%"],
  ["91%", "99%", "95%", "100%", "93%", "28%"],
  ["98%", "90%", "55%"],
];

/** One stored page, what it proves, and where the report uses it. uses: the page was opened for one fact or ratio, so the third panel will be there. */
export const SourceSkeleton = ({ uses }: { uses: boolean }) => (
  <main className="work reading" aria-busy>
    <section className="panel stack">
      <div className="row head">
        <div className="grow">
          <h2>
            <Lines w={["94%", "62%"]} />
          </h2>
          <small>
            <Words w={150} />
          </small>
        </div>
        <Block w={78} h={44} />
      </div>
      <div className="paper" style={{ height: "100vh" }}>
        {TEXT.map((lines, index) => (
          <p key={index}>
            <Lines w={lines} />
          </p>
        ))}
        <p>
          <Lines w={["94%", "100%", "89%", "97%", "71%"]} />
        </p>
      </div>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <Block w={130} h={44} />
        <span className="hint">
          <Words w={84} />
        </span>
        <Block w={106} h={44} />
      </div>
    </section>
    <section className="panel stack">
      <div>
        <h2>
          <Words w="58%" />
        </h2>
        <p className="big" style={{ marginTop: 8 }}>
          <Words w={210} />
        </p>
      </div>
      <dl className="facts">
        <Times n={5}>
          {(index) => (
            <div key={index}>
              <dt>
                <Words w={[58, 72, 66, 90, 102][index]!} />
              </dt>
              <dd>
                <Words w={[140, 170, 96, 120, 110][index]!} />
              </dd>
            </div>
          )}
        </Times>
      </dl>
      <div>
        <h3 style={{ marginBottom: 8 }}>
          <Words w={110} />
        </h3>
        <blockquote>
          <Lines w={["96%", "88%", "52%"]} />
        </blockquote>
      </div>
    </section>
    {uses && (
      <aside className="panel stack">
        <h2>Used in</h2>
        <ul className="bul">
          <Times n={3}>
            {(index) => (
              <li key={index}>
                <Words w={["70%", "88%", "62%"][index]!} />
              </li>
            )}
          </Times>
        </ul>
      </aside>
    )}
    <Waiting words="Opening the source…" />
  </main>
);
