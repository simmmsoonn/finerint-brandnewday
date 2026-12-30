/** Where to go after signing in. Only a path on this site counts, so a link can't send a person somewhere else. */
export function nextPath(wanted: string | null | undefined): string {
  if (!wanted || !wanted.startsWith("/")) return "/";
  try {
    const url = new URL(wanted, "http://same.site");
    if (url.origin !== "http://same.site" || url.pathname.startsWith("//")) return "/";
    return /^\/(login|reset-password)(\/|$)/.test(url.pathname) ? "/" : url.pathname + url.search + url.hash;
  } catch {
    return "/";
  }
}
