"use client";
import { useId, useState, type ReactNode } from "react";
import { DetectiveDuck, Logo } from "@/components/icons";
import "@/styles/login.css";

export const EMAIL = /^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$/;
export const BAD_EMAIL = "Enter an email address, such as you@company.com.";
export const SHORT_PASSWORD = "Use a password with 10 characters or more.";

/** The white card on every screen before login. */
export const Card = ({ title, children }: { title: ReactNode; children: ReactNode }) => (
  <div className="pg-login">
    <div className="app login">
      <main className="lcard">
        <section className="lform">
          <p className="brand">
            <Logo />
            Fine Print
          </p>
          <div className="lmid">
            <h1>{title}</h1>
            {children}
          </div>
        </section>
      </main>
    </div>
  </div>
);

/** The fields and their button. The browser isn't asked to check them, so the problems are in our own words. */
export const Fields = ({ onSubmit, children }: { onSubmit: () => void; children: ReactNode }) => (
  <form
    className="lfields"
    noValidate
    onSubmit={(event) => {
      event.preventDefault();
      onSubmit();
    }}
  >
    <DetectiveDuck />
    {children}
  </form>
);

export const Problem = ({ id, children }: { id?: string; children?: ReactNode }) =>
  children ? (
    <p className="lerr" id={id} role="alert">
      {children}
    </p>
  ) : null;

type FieldProps = { value: string; onChange: (value: string) => void; problem?: string | null; autoFocus?: boolean };

export function EmailField({ value, onChange, problem, autoFocus }: FieldProps) {
  const id = useId();
  return (
    <div className="lbox">
      <label className="lf">
        Email
        <input className="field" type="email" name="email" autoComplete="email" placeholder="you@company.com" maxLength={254} autoFocus={autoFocus} value={value} onChange={(event) => onChange(event.target.value)} aria-invalid={Boolean(problem)} aria-describedby={problem ? id : undefined} />
      </label>
      <Problem id={id}>{problem}</Problem>
    </div>
  );
}

export function PasswordField({ value, onChange, problem, autoFocus, isNew, label = "Password" }: FieldProps & { isNew?: boolean; label?: string }) {
  const [shown, setShown] = useState(false);
  const id = useId();
  return (
    <div className="lbox">
      <div className="lf">
        <label htmlFor={`${id}-field`}>{label}</label>
        <span className="box">
          <input id={`${id}-field`} className="field" type={shown ? "text" : "password"} name="password" autoComplete={isNew ? "new-password" : "current-password"} placeholder={isNew ? "At least 10 characters" : "Your password"} maxLength={200} autoFocus={autoFocus} value={value} onChange={(event) => onChange(event.target.value)} aria-invalid={Boolean(problem)} aria-describedby={problem ? `${id}-problem` : undefined} />
          <button className="eye" type="button" aria-label={shown ? "Hide password" : "Show password"} onClick={() => setShown(!shown)}>
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
              <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" />
              <circle cx="12" cy="12" r="3" />
              {!shown && <path d="M4 4l16 16" />}
            </svg>
          </button>
        </span>
      </div>
      <Problem id={`${id}-problem`}>{problem}</Problem>
    </div>
  );
}
