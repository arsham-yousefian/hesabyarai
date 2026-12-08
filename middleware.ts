import { NextRequest, NextResponse } from "next/server";
const protectedRoots = ["/dashboard", "/accounting", "/sales", "/purchases", "/expenses", "/income", "/receivables", "/banking", "/reports", "/people", "/assistant", "/settings"]
export function middleware(request: NextRequest) {
  const path = request.nextUrl.pathname;
  const isProtected = protectedRoots.some(root => path === root || path.startsWith(`${root}/`));
  const hasSessionCookie = Boolean(request.cookies.get("hesabyar_session")?.value);
  if (isProtected && hasSessionCookie && !request.cookies.get("hesabyar_active_company")?.value) return NextResponse.redirect(new URL("/companies", request.url));
  if (isProtected && !hasSessionCookie) { const url = new URL("/login", request.url); url.searchParams.set("next", path); return NextResponse.redirect(url); }
  if ((path === "/login" || path === "/register") && hasSessionCookie) return NextResponse.redirect(new URL("/companies", request.url));
  return NextResponse.next();
}
export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico|fonts/|api/).*)"] };
