import Link from "next/link";
import { Block, Times, Waiting, Words } from "@/components/Skeleton";
import "@/styles/cases.css";

/** My cases. */
export const CasesSkeleton = () => (
  <main className="home" aria-busy>
    <div className="row">
      <h1>My cases</h1>
      <Block w={220} h={44} />
      <Block w={160} h={44} />
      <Link className="btn main" href="/cases/new">
        New case
      </Link>
    </div>
    <ul className="cards">
      <Times n={4}>
        {(index) => (
          <li className="card" key={index}>
            <Block w={30} h={30} />
            <h2>
              <Words w={[170, 130, 190, 150][index]!} />
            </h2>
            <p className="hint">
              <Words w={150} />
            </p>
            <p className="status">
              <Words w={110} />
            </p>
          </li>
        )}
      </Times>
    </ul>
    <Waiting words="Opening your cases…" />
  </main>
);
