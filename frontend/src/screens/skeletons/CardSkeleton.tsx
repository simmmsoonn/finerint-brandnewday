import { DetectiveDuck } from "@/components/icons";
import { Block, Lines, Times, Waiting, Words } from "@/components/Skeleton";
import "@/styles/state.css";

/** The card with a duck: the plan is being made, the company isn't from Hong Kong, or the run has ended. kept: with the four numbers of a run that ended. */
export const CardSkeleton = ({ kept = false }: { kept?: boolean }) => (
  <main className="state" aria-busy>
    <section className="scard">
      <span className="shade" aria-hidden>
        <DetectiveDuck />
      </span>
      <h1>
        <Words w="62%" />
      </h1>
      <p className="lead">
        <Lines w={["88%", "46%"]} />
      </p>
      {kept ? (
        <div className="kept">
          <Times n={4}>
            {(index) => (
              <div key={index}>
                <b>
                  <Words w={34} />
                </b>
                <span>
                  <Words w="70%" />
                </span>
              </div>
            )}
          </Times>
        </div>
      ) : (
        <>
          <Block h={14} look="pill" />
          <Block h={82} />
        </>
      )}
      <div className="sbtns">
        <Block w={130} h={44} />
        {kept && <Block w={160} h={44} />}
      </div>
      <Waiting words="Opening the case…" />
    </section>
  </main>
);
