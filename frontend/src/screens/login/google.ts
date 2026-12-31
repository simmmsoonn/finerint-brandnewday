/** Google Identity Services: loads Google's own script, and only when Google sign-in is set up. */
type Setup = { client_id: string; nonce: string; callback: (answer: { credential?: string }) => void; ux_mode: "popup" };
type ButtonLook = { type: "standard"; size: "large"; width: number; text: "continue_with" };
type GoogleId = { initialize: (setup: Setup) => void; renderButton: (place: HTMLElement, look: ButtonLook) => void };

const SCRIPT = "https://accounts.google.com/gsi/client";
const found = () => (window as { google?: { accounts?: { id?: GoogleId } } }).google?.accounts?.id;
let loading: Promise<GoogleId> | null = null;

export function loadGoogle(): Promise<GoogleId> {
  loading ??= new Promise<GoogleId>((resolve, reject) => {
    const ready = found();
    if (ready) return resolve(ready);
    const script = Object.assign(document.createElement("script"), { src: SCRIPT, async: true });
    const fail = () => {
      loading = null;
      script.remove();
      reject(new Error("Google sign-in couldn't load. Check your connection, or use your email and password."));
    };
    script.onload = () => {
      const id = found();
      if (id) resolve(id);
      else fail();
    };
    script.onerror = fail;
    document.head.append(script);
  });
  return loading;
}
