import { DetectiveDuck } from "@/components/icons";
import { Block, Waiting, Words } from "@/components/Skeleton";
import { Card } from "../login/parts";

const Field = ({ w }: { w: number }) => (
  <div className="lf">
    <span>
      <Words w={w} />
    </span>
    <Block h={48} />
  </div>
);

/** The card before login, until the page knows which form it shows. */
export const LoginSkeleton = () => (
  <Card title={<Words w={170} />}>
    <p className="lsub">
      <Words w={210} />
    </p>
    <div className="lfields" aria-busy>
      <DetectiveDuck />
      <Field w={38} />
      <Field w={64} />
      <span className="link right">
        <Words w={112} />
      </span>
      <Block h={50} />
    </div>
    <div className="or">
      <span>
        <Words w={112} />
      </span>
    </div>
    <div className="gwrap">
      <Block w={64} h={52} />
    </div>
    <p className="hint" style={{ padding: "8px 2px" }}>
      <Words w={190} />
    </p>
    <Waiting words="Opening the sign-in page…" />
  </Card>
);

/** The card for a new password, until the code in the address was read. */
export const ResetSkeleton = () => (
  <Card title="Set a new password">
    <p className="lsub">
      <Words w={180} />
    </p>
    <div className="lfields" aria-busy>
      <DetectiveDuck />
      <Field w={98} />
      <Block h={50} />
    </div>
    <p className="hint">
      <Words w={230} />
    </p>
    <Waiting words="Opening the page…" />
  </Card>
);
