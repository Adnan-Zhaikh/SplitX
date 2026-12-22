/**
 * Where to send someone after they sign in. Honors `?next=/some/path` (used when
 * a signed-out person opens an invitation link) but only for same-site paths, so
 * the parameter can't be abused as an open redirect.
 */
export function getPostLoginRedirect(fallback = "/dashboard"): string {
  if (typeof window === "undefined") return fallback;
  const next = new URLSearchParams(window.location.search).get("next");
  if (next && next.startsWith("/") && !next.startsWith("//") && !next.includes("\\")) return next;
  return fallback;
}

/** `/login?next=/invite/abc` */
export function loginUrlWithNext(path: string): string {
  return `/login?next=${encodeURIComponent(path)}`;
}

export function registerUrlWithNext(path: string): string {
  return `/register?next=${encodeURIComponent(path)}`;
}
