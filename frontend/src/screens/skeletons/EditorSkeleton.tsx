import type { Case } from "@/api/types";
import { Block, Lines, Times, Waiting, Words } from "@/components/Skeleton";
import type { Design } from "@/lib/designs";
import { GOAL_NAMES, shortName } from "@/lib/words";
import { Skyline } from "../editor/SheetPage";
import "@/styles/designs.css";
import "@/styles/editor.css";

/** The report in its design. The cover is the real one of that design, and only its words are missing. older: that version can't be edited, so it has no tools. */
export const EditorSkeleton = ({ current, design, older }: { current?: Case; design: Design; older: boolean }) => (
  <main className="ed" aria-busy>
    <div className="edbar">
      <div className="row">
        <Block w={57} h={44} />
        <div className="grow">
          <h1>{current ? `${shortName(current.company.legal_name)}, ${GOAL_NAMES[current.goal].toLowerCase()} report` : <Words w={280} />}</h1>
          <p className="hint">
            {design.label} design. <Words w={200} />
          </p>
        </div>
        {!older && <Block w={130} h={44} />}
        <Block w={64} h={44} />
        <Block w={138} h={44} />
      </div>
      {!older && (
        <div className="tools">
          <Tools n={2} />
          <span className="tsep" />
          <span className="tb" style={{ width: 135 }}>
            <Block w={112} h={18} />
          </span>
          <span className="tsep" />
          <Tools n={4} />
          <span className="tsep" />
          <Tools n={4} />
        </div>
      )}
    </div>
    <div className="edroom">
      <div className="outline">
        <h2>Outline</h2>
        <Times n={11}>
          {(index) => (
            <p key={index} style={{ padding: "9px 10px" }}>
              <Words w={["62%", "78%", "54%", "88%"][index % 4]!} />
            </p>
          )}
        </Times>
      </div>
      <div className={`sheets d-${design.name}`}>
        <section className="sheet cover">
          <div className="sky">
            {design.name === "house" && <Skyline />}
            <p className="skytop">
              <b>
                <Words w={170} />
              </b>
              <span>
                <Words w={110} />
              </span>
            </p>
            <p className="stamp">
              <small>
                <Words w={90} />
              </small>
              <b>
                <Words w={290} />
              </b>
              <small>
                <Words w={250} />
              </small>
            </p>
          </div>
          <div className="pbody">
            <h1>
              <Words w="76%" />
            </h1>
            <p className="lead">
              <Words w="64%" />
            </p>
            <div className="two2" style={{ marginTop: 24 }}>
              <Times n={4}>
                {(index) => (
                  <div key={index}>
                    <p className="num">
                      <Words w={80} />
                    </p>
                    <p>
                      <Lines w={["92%", "58%"]} />
                    </p>
                  </div>
                )}
              </Times>
            </div>
          </div>
          <Foot />
        </section>
        <section className="sheet first">
          <header className="phead">
            <span>
              <Words w={190} />
            </span>
            <span>
              <Words w={120} />
            </span>
          </header>
          <div className="pbody">
            <h1>
              <Words w="44%" />
            </h1>
            <p>
              <Lines w={["97%", "100%", "93%", "98%", "54%"]} />
            </p>
            <p>
              <Lines w={["100%", "91%", "96%", "38%"]} />
            </p>
          </div>
          <Foot />
        </section>
      </div>
    </div>
    <Waiting words="Opening the report…" />
  </main>
);

const Tools = ({ n }: { n: number }) => (
  <Times n={n}>
    {(index) => (
      <span className="tb" key={index}>
        <Block w={18} h={18} />
      </span>
    )}
  </Times>
);

const Foot = () => (
  <footer className="pfoot">
    <span>
      <b>Draft recommendation. Not advice.</b>
      <br />
      <Words w={230} />
    </span>
  </footer>
);
