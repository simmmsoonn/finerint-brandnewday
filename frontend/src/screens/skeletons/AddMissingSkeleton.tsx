import { Block, Lines, Times, Waiting, Words } from "@/components/Skeleton";

/** The form in the "Add what was missing" window. */
export const AddMissingSkeleton = () => (
  <div className="addm" aria-busy>
    <p className="hint">
      <Lines w={["96%", "58%"]} />
    </p>
    <section>
      <h3>
        <Words w={170} />
      </h3>
      <Times n={2}>
        {(index) => (
          <div className="ask" key={index}>
            <span>
              <Words w={["46%", "68%", "54%"][index]!} />
            </span>
            <Block h={44} />
          </div>
        )}
      </Times>
    </section>
    <section className="zone">
      <h2>Your files</h2>
      <Block h={74} />
    </section>
    <div className="ends">
      <Block w={84} h={44} />
      <Block w={162} h={44} />
    </div>
    <Waiting words="Opening the form…" />
  </div>
);
