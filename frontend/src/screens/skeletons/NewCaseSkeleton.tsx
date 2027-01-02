import { Block, Times, Waiting, Words } from "@/components/Skeleton";
import "@/styles/new-case.css";

const Field = ({ w, h = 44 }: { w: number; h?: number }) => (
  <label>
    <span>
      <Words w={w} />
    </span>
    <Block h={h} />
  </label>
);

/** The form for a new case. It needs no data, so this only shows while the page's own code is on its way. */
export const NewCaseSkeleton = () => (
  <main className="home newc" aria-busy>
    <div>
      <h1>What are you deciding?</h1>
      <p className="hint" style={{ marginTop: 6, fontSize: 16 }}>
        Hong Kong companies only.
      </p>
    </div>
    <div className="gcards">
      <Times n={3}>
        {(index) => (
          <div className="gcard" key={index}>
            <Block w={28} h={28} />
            <span>
              <b>
                <Words w={[90, 124, 130][index]!} />
              </b>
              <small>
                <Words w={[96, 110, 138][index]!} />
              </small>
            </span>
            <Block w={20} h={20} look="round" />
          </div>
        )}
      </Times>
    </div>
    <div className="ncols">
      <div className="nleft">
        <section className="zone">
          <h2>The company</h2>
          <div className="nm">
            <Field w={118} h={52} />
            <Field w={82} h={52} />
          </div>
          <div className="fields">
            <Field w={120} />
            <Field w={164} />
          </div>
          <div className="wide">
            <span>
              <Words w={240} />
            </span>
            <Block h={44} />
          </div>
        </section>
        <section className="zone">
          <h2>The loan</h2>
          <div className="fields">
            <Field w={58} />
            <Field w={108} />
            <Field w={62} />
          </div>
          <div className="row">
            <p className="hint grow">
              <Words w="min(380px,70vw)" />
            </p>
            <Block w={134} h={38} />
          </div>
        </section>
        <section className="zone">
          <div className="row">
            <h2 className="grow">Your files</h2>
          </div>
          <div className="drop">
            <span className="grow">
              <Words w="min(320px,62vw)" />
              <br />
              <small>
                <Words w="min(280px,54vw)" />
              </small>
            </span>
            <Block w={122} h={44} />
          </div>
        </section>
      </div>
      <aside className="sum">
        <h2>Your case</h2>
        <dl>
          <Times n={4}>
            {(index) => (
              <div key={index}>
                <dt>
                  <Words w={[54, 62, 34, 32][index]!} />
                </dt>
                <dd>
                  <Words w={[84, 142, 108, 46][index]!} />
                </dd>
              </div>
            )}
          </Times>
        </dl>
        <Block h={44} />
        <p className="hint">
          <Words w={178} />
        </p>
        <Block h={44} />
        <div className="nexts">
          <h3>What happens next</h3>
          <ol>
            <li>We draft the research questions</li>
            <li>You check and approve them</li>
            <li>The agents write the report, in about 10 to 20 minutes</li>
          </ol>
        </div>
      </aside>
    </div>
    <Waiting words="Opening the form…" />
  </main>
);
