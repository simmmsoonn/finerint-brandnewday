"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, ApiError, messageOf } from "@/api/client";
import { keys } from "@/api/hooks";
import type { LoggedIn } from "@/api/types";
import { GoogleIcon } from "@/components/icons";
import { loadGoogle } from "./google";
import { Problem } from "./parts";

const NOT_SET_UP = "Google sign-in isn't set up yet. Use your email and password.";

/** Our own button. Once Google is ready, Google's real button lies over it unseen, because only a press on that one opens Google's window. */
export function GoogleButton({ onStart, onDone, onFail }: { onStart: () => void; onDone: (person: LoggedIn) => void; onFail: () => void }) {
  const place = useRef<HTMLSpanElement>(null);
  const client = useQueryClient();
  const [ready, setReady] = useState(false);
  const [pressed, setPressed] = useState(false);
  const [broken, setBroken] = useState<string | null>(null);
  // The one-time code lasts 10 minutes, so a fresh one is fetched before that
  const setup = useQuery({ queryKey: ["google-setup"], queryFn: () => api<{ client_id: string; nonce: string }>("/api/auth/google"), retry: false, gcTime: 0, staleTime: 480_000, refetchInterval: (query) => (query.state.data ? 540_000 : false) });
  const enter = useMutation({
    mutationFn: (credential: string) => api<LoggedIn>("/api/auth/google", { method: "POST", body: { credential } }),
    onMutate: onStart,
    onSuccess: (person) => {
      client.clear();
      client.setQueryData(keys.me, { name: person.name, email: person.email });
      onDone(person);
    },
    onError: () => {
      onFail();
      void setup.refetch();
    },
  });
  const send = useRef(enter.mutate);
  useEffect(() => {
    send.current = enter.mutate;
  });

  const { client_id, nonce } = setup.data ?? {};
  useEffect(() => {
    if (!client_id || !nonce) return;
    let gone = false;
    loadGoogle()
      .then((google) => {
        if (gone || !place.current) return;
        google.initialize({ client_id, nonce, ux_mode: "popup", callback: ({ credential }) => credential && send.current(credential) });
        place.current.replaceChildren();
        google.renderButton(place.current, { type: "standard", size: "large", width: 200, text: "continue_with" });
        setBroken(null);
        setReady(true);
      })
      .catch((error) => !gone && setBroken(messageOf(error)));
    return () => {
      gone = true;
    };
  }, [client_id, nonce]);

  const problem = setup.error instanceof ApiError && setup.error.code === "google_not_set_up" ? NOT_SET_UP : setup.error ? messageOf(setup.error) : broken;
  return (
    <>
      <div className="gwrap">
        <button className="gicon" type="button" aria-label="Continue with Google" aria-hidden={ready || undefined} tabIndex={ready ? -1 : undefined} disabled={enter.isPending} onClick={() => setPressed(true)}>
          <GoogleIcon />
        </button>
        <span className="greal" ref={place} />
      </div>
      <Problem>{enter.error ? messageOf(enter.error) : pressed && !ready ? (problem ?? "Google sign-in is still loading. Try again in a moment.") : null}</Problem>
    </>
  );
}
