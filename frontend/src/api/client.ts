/** Every request to the backend goes through here. The login is an HttpOnly cookie, so the app never holds a token. */
export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

type Options = { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown; form?: FormData; signal?: AbortSignal };

async function send(path: string, { method = "GET", body, form, signal }: Options): Promise<Response> {
  let reply: Response;
  try {
    reply = await fetch(API + path, {
      method,
      credentials: "include",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: form ?? (body === undefined ? undefined : JSON.stringify(body)),
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(0, "offline", "We can't reach the Fine Print server. Check that it is running, then try again.");
  }
  if (reply.ok) return reply;
  const problem = await reply.json().catch(() => null);
  throw new ApiError(reply.status, problem?.code ?? "error", problem?.message ?? "Something went wrong. Please try again.");
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const reply = await send(path, options);
  return (reply.status === 204 ? undefined : await reply.json()) as T;
}

/** Saves a file from the backend under the name that the backend gives it. */
export async function download(path: string, fallback: string): Promise<void> {
  const reply = await send(path, {});
  const name = /filename="([^"]+)"/.exec(reply.headers.get("content-disposition") ?? "")?.[1] ?? fallback;
  const url = URL.createObjectURL(await reply.blob());
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** Uploads with progress, which fetch can't report. */
export function upload<T>(path: string, form: FormData, onProgress?: (share: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", API + path);
    request.withCredentials = true;
    request.upload.onprogress = (event) => event.lengthComputable && onProgress?.(event.loaded / event.total);
    request.onerror = () => reject(new ApiError(0, "offline", "We can't reach the Fine Print server. Check that it is running, then try again."));
    request.onload = () => {
      let body = null;
      try {
        body = JSON.parse(request.responseText);
      } catch {}
      if (request.status >= 200 && request.status < 300) resolve(body as T);
      else reject(new ApiError(request.status, body?.code ?? "error", body?.message ?? "The file couldn't be uploaded. Please try again."));
    };
    request.send(form);
  });
}

export const messageOf = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong. Please try again.");
