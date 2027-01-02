import { Block, Lines, Times, Waiting, Words } from "@/components/Skeleton";
import { STEPS } from "@/lib/progress";
import { Flow } from "../Flow";
import { ROOMS } from "../rooms";
import "@/styles/progress.css";

/** The research: the empty funnel, the rooms with the shadow of each duck, and the log. */
export const ResearchSkeleton = () => (
  <main className="watch" aria-busy>
    <div className="upper">
      <div className="row">
        <div className="grow">
          <h1>
            <Words w="min(340px,70vw)" />
          </h1>
          <p className="hint" style={{ marginTop: 2, fontSize: 15 }}>
            <Words w="min(520px,80vw)" />
          </p>
        </div>
        <Block w={190} h={44} />
      </div>
      <section className="funnel">
        <Flow fill={0} />
        <ol>
          {STEPS.map((name) => (
            <li key={name}>
              <b>
                <Words w={26} />
              </b>
              <span>{name}</span>
            </li>
          ))}
        </ol>
      </section>
    </div>
    <div className="floor">
      <div className="rooms">
        {ROOMS.map(({ room, look, name }) => (
          <section key={room} className={`rm ${look} off idle`}>
            <div className="art shade" aria-hidden>
              <span className="spr" />
            </div>
            <h2 className="tagname">{name}</h2>
          </section>
        ))}
      </div>
      <section className="alog">
        <h2>Agent Log</h2>
        <ol>
          <Times n={9}>
            {(index) => (
              <li key={index}>
                <Block w={10} h={10} />
                <span>
                  <Lines w={index % 2 ? ["88%"] : ["96%", ["64%", "40%", "72%"][index % 3]!]} />
                </span>
                <small>
                  <Words w={34} />
                </small>
              </li>
            )}
          </Times>
        </ol>
      </section>
    </div>
    <Waiting words="Opening the research…" />
  </main>
);
