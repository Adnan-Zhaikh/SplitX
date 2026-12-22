import type { NextRequest } from "next/server";

/**
 * Same-origin proxy from the browser to the Django API.
 *
 * Why a proxy: the browser then only talks to this origin, so the refresh-token cookie stays
 * first-party (Safari and Chrome block cross-site cookies) and no CORS setup is needed.
 *
 * Why not `rewrites()`: Django's routes all end in "/", but Next.js strips the trailing slash before
 * forwarding a rewrite, so Django answers every request with a redirect loop. Here the slash is
 * added back explicitly.
 *
 * BACKEND_ORIGIN is read at runtime (no rebuild needed to change it):
 *   local:       http://localhost:8000
 *   production:  https://<your-render-service>.onrender.com
 */
export const dynamic = "force-dynamic";
export const runtime = "nodejs";

type RouteContext = { params: Promise<{ path: string[] }> };

/** Request headers that must not be copied to the upstream request. */
const HOP_BY_HOP = new Set([
  "host",
  "connection",
  "content-length",
  "transfer-encoding",
  "keep-alive",
  "upgrade",
  // The backend's own host (e.g. Render) sets these correctly for its connection.
  "x-forwarded-host",
  "x-forwarded-proto",
  "x-forwarded-port",
]);
/** Response headers that no longer describe the body once fetch() has decoded it. */
const STRIP_FROM_RESPONSE = new Set(["content-encoding", "content-length", "transfer-encoding", "connection", "set-cookie"]);

async function proxy(request: NextRequest, context: RouteContext): Promise<Response> {
  const origin = (process.env.BACKEND_ORIGIN || "http://localhost:8000").replace(/\/+$/, "");
  const { path } = await context.params;
  const target = `${origin}/api/${path.map(encodeURIComponent).join("/")}/${request.nextUrl.search}`;

  const headers = new Headers();
  request.headers.forEach((value, key) => {
    if (!HOP_BY_HOP.has(key.toLowerCase())) headers.set(key, value);
  });
  const hasBody = request.method !== "GET" && request.method !== "HEAD";

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body: hasBody ? await request.arrayBuffer() : undefined,
      redirect: "manual",
      cache: "no-store",
    });
  } catch {
    return Response.json({ detail: "The SplitX server is unreachable right now. Try again in a moment." }, { status: 502 });
  }

  const responseHeaders = new Headers();
  upstream.headers.forEach((value, key) => {
    if (!STRIP_FROM_RESPONSE.has(key.toLowerCase())) responseHeaders.set(key, value);
  });
  // Several Set-Cookie headers (refresh + CSRF) must stay separate, so they are appended one by one.
  for (const cookie of upstream.headers.getSetCookie()) responseHeaders.append("set-cookie", cookie);

  return new Response(upstream.status === 204 || upstream.status === 304 ? null : upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: responseHeaders,
  });
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
export const OPTIONS = proxy;
export const HEAD = proxy;
