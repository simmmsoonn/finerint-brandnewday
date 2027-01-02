"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, messageOf } from "@/api/client";
import { useSignIn } from "@/api/hooks";
import { AskForLink } from "./Login";
import { ResetSkeleton } from "./skeletons/LoginSkeleton";
import { Card, Fields, PasswordField, Problem, SHORT_PASSWORD } from "./login/parts";

/** Takes the code out of the address, so it doesn't stay in the address bar or the history. */
function takeCode(): string | null {
  const code = new URLSearchParams(window.location.hash.slice(1)).get("code");
  if (code) window.history.replaceState(null, "", window.location.pathname);
  return code;
}

export function ResetPassword() {
  const router = useRouter();
  const [code, setCode] = useState<string | null>(null); // Null until the address was read. Empty if it had no code
  const [password, setPassword] = useState("");
  const [short, setShort] = useState(false);
  const [email, setEmail] = useState("");
  const reset = useSignIn("/api/auth/reset");
  const { reset: forget } = reset;

  useEffect(() => {
    const read = () => {
      const found = takeCode();
      setCode((old) => found ?? old ?? "");
      if (found) forget();
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, [forget]);

  if (code === null) return <ResetSkeleton />;
  const refused = reset.error instanceof ApiError && reset.error.code === "reset_refused";
  if (!code || refused)
    return (
      <Card title="This link doesn't work anymore">
        <p className="lsub">It was already used, or it&apos;s older than 30 minutes. Ask for a new one.</p>
        <AskForLink email={email} setEmail={setEmail} onSent={() => router.push("/login?view=sent")} label="Send a new link" />
        <p className="hint">
          <Link className="link" href="/login">
            Back to sign in
          </Link>
        </p>
      </Card>
    );
  const submit = () => {
    if (reset.isPending) return;
    setShort(password.length < 10);
    if (password.length >= 10) reset.mutate({ code, password }, { onSuccess: () => router.replace("/") });
  };
  return (
    <Card title="Set a new password">
      <p className="lsub">Use 10 characters or more.</p>
      <Fields onSubmit={submit}>
        <PasswordField
          label="New password"
          isNew
          value={password}
          onChange={(value) => {
            setPassword(value);
            setShort(false);
            if (reset.error) forget();
          }}
          problem={short ? SHORT_PASSWORD : null}
        />
        <Problem>{reset.error ? messageOf(reset.error) : null}</Problem>
        <button className="btn main lgo" type="submit" disabled={reset.isPending}>
          {reset.isPending ? "Saving…" : "Save and sign in"}
        </button>
      </Fields>
      <p className="hint">This signs you out everywhere else.</p>
    </Card>
  );
}
