"use client";
import { useMutation } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, ApiError, messageOf } from "@/api/client";
import { useMe, useSignIn } from "@/api/hooks";
import type { LoggedIn } from "@/api/types";
import { DetectiveDuck } from "@/components/icons";
import { nextPath } from "@/lib/next-path";
import { GoogleButton } from "./login/GoogleButton";
import { BAD_EMAIL, Card, EMAIL, EmailField, Fields, PasswordField, Problem, SHORT_PASSWORD } from "./login/parts";

type View = "login" | "signup" | "forgot" | "sent";
const VIEWS: View[] = ["login", "signup", "forgot", "sent"];

export function Login() {
  const router = useRouter();
  const search = useSearchParams();
  const me = useMe();
  const wanted = search.get("view") as View;
  const view = VIEWS.includes(wanted) ? wanted : "login";
  const next = nextPath(search.get("next"));
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const entering = useRef(false);
  const [moved, setMoved] = useState(false); // The keyboard follows a change of view, but nothing is focused on arrival

  const here = Boolean(me.data);
  useEffect(() => {
    if (here && !entering.current) router.replace(next);
  }, [here, next, router]);

  const go = (to: View) => {
    setMoved(true);
    const query = new URLSearchParams();
    if (to !== "login") query.set("view", to);
    if (next !== "/") query.set("next", next);
    router.push(query.size ? `/login?${query}` : "/login");
  };
  const enter = {
    onStart: () => void (entering.current = true),
    onFail: () => void (entering.current = false),
    onDone: (person: LoggedIn) => (person.notice ? setNotice(person.notice) : router.replace(next)),
  };

  if (notice)
    return (
      <Card title="You're signed in">
        <p className="lsub" role="status">
          {notice}
        </p>
        <div className="lfields">
          <DetectiveDuck onButton />
          <button className="btn main lgo" type="button" onClick={() => router.replace(next)}>
            Go on
          </button>
        </div>
      </Card>
    );
  if (view === "forgot") return <Forgot email={email} setEmail={setEmail} go={go} focus={moved} />;
  if (view === "sent") return <Sent go={go} />;
  return <Enter key={view} isNew={view === "signup"} email={email} setEmail={setEmail} go={go} focus={moved} {...enter} />;
}

type Shared = { email: string; setEmail: (email: string) => void; go: (to: View) => void; focus: boolean };

function Enter({ isNew, email, setEmail, go, focus, onStart, onDone, onFail }: Shared & { isNew: boolean; onStart: () => void; onDone: (person: LoggedIn) => void; onFail: () => void }) {
  const signIn = useSignIn(isNew ? "/api/auth/register" : "/api/auth/login");
  const [password, setPassword] = useState("");
  const [bad, setBad] = useState<{ email?: string; password?: string }>({});
  const change = (set: (value: string) => void) => (value: string) => {
    set(value);
    setBad({});
    if (signIn.error) signIn.reset();
  };
  const submit = () => {
    if (signIn.isPending) return;
    const problems = { email: EMAIL.test(email) ? undefined : BAD_EMAIL, password: isNew ? (password.length < 10 ? SHORT_PASSWORD : undefined) : password ? undefined : "Enter your password." };
    setBad(problems);
    if (problems.email || problems.password) return;
    onStart();
    signIn.mutate({ email: email.trim(), password }, { onSuccess: onDone, onError: onFail });
  };
  const code = signIn.error instanceof ApiError ? signIn.error.code : "";
  const said = signIn.error ? messageOf(signIn.error) : null;
  const byEmail = code === "email_taken";
  const byPassword = code === "wrong_login" || code === "password_too_short";
  return (
    <Card title={isNew ? "Create your account" : "Welcome!"}>
      <p className="lsub">{isNew ? "Only you can open the cases in it." : "Sign in to open your cases."}</p>
      <Fields onSubmit={submit}>
        <EmailField value={email} onChange={change(setEmail)} problem={bad.email ?? (byEmail ? said : null)} autoFocus={focus} />
        <PasswordField value={password} onChange={change(setPassword)} problem={bad.password ?? (byPassword ? said : null)} isNew={isNew} />
        {!isNew && (
          <button className="link right" type="button" onClick={() => go("forgot")}>
            Forgot password?
          </button>
        )}
        {!byEmail && !byPassword && <Problem>{said}</Problem>}
        <button className="btn main lgo" type="submit" disabled={signIn.isPending}>
          {isNew ? (signIn.isPending ? "Creating your account…" : "Create account") : signIn.isPending ? "Signing in…" : "Sign in"}
        </button>
      </Fields>
      <div className="or">
        <span>Or continue with</span>
      </div>
      <GoogleButton onStart={onStart} onDone={onDone} onFail={onFail} />
      <p className="hint">
        {isNew ? "Already have an account? " : "New here? "}
        <button className="link" type="button" onClick={() => go(isNew ? "login" : "signup")}>
          {isNew ? "Sign in" : "Create an account"}
        </button>
      </p>
    </Card>
  );
}

/** Asks for the email with a link. Also used by the "link doesn't work anymore" screen. */
export function AskForLink({ email, setEmail, onSent, label, focus }: { focus?: boolean; email: string; setEmail: (email: string) => void; onSent: () => void; label: string }) {
  const [bad, setBad] = useState(false);
  const ask = useMutation({ mutationFn: () => api("/api/auth/forgot", { method: "POST", body: { email: email.trim() } }), onSuccess: onSent });
  return (
    <Fields
      onSubmit={() => {
        setBad(!EMAIL.test(email));
        if (EMAIL.test(email) && !ask.isPending) ask.mutate();
      }}
    >
      <EmailField
        value={email}
        onChange={(value) => {
          setEmail(value);
          setBad(false);
          ask.reset();
        }}
        problem={bad ? BAD_EMAIL : ask.error ? messageOf(ask.error) : null}
        autoFocus={focus}
      />
      <button className="btn main lgo" type="submit" disabled={ask.isPending}>
        {ask.isPending ? "Sending…" : label}
      </button>
    </Fields>
  );
}

const Forgot = ({ email, setEmail, go, focus }: Shared) => (
  <Card title="Reset your password">
    <p className="lsub">Enter your email and we&apos;ll send you a link to choose a new one.</p>
    <AskForLink email={email} setEmail={setEmail} onSent={() => go("sent")} label="Send the link" focus={focus} />
    <p className="hint">
      <button className="link" type="button" onClick={() => go("login")}>
        Back to sign in
      </button>
    </p>
  </Card>
);

const Sent = ({ go }: Pick<Shared, "go">) => (
  <Card title="Check your email">
    <p className="lsub" role="status">
      If that email has an account, a reset link is on its way. It works once, for 30 minutes.
    </p>
    <div className="lfields">
      <DetectiveDuck onButton />
      <button className="btn wide" type="button" onClick={() => go("login")}>
        Back to sign in
      </button>
    </div>
    <p className="hint">
      Nothing arrived? Check your spam folder, or{" "}
      <button className="link" type="button" onClick={() => go("forgot")}>
        try again
      </button>
    </p>
  </Card>
);
