import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1"]);

export function middleware(request: NextRequest) {
  const host = request.headers.get("host")?.split(":")[0]?.toLowerCase() || "";
  const { pathname } = request.nextUrl;

  if (LOCAL_HOSTS.has(host) || host.endsWith(".vercel.app")) {
    return NextResponse.next();
  }

  if (pathname.startsWith("/portal") || pathname.startsWith("/api")) {
    return NextResponse.next();
  }

  if (
    pathname.startsWith("/login") ||
    pathname.startsWith("/book") ||
    pathname.startsWith("/p/") ||
    pathname.startsWith("/r/")
  ) {
    return NextResponse.next();
  }

  const url = request.nextUrl.clone();
  url.pathname = "/portal";
  url.searchParams.set("portalHost", host);
  return NextResponse.rewrite(url);
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
