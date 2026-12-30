import { NextResponse } from "next/server";
import { portalCookie, sessionCookie } from "../settings";

const ROLE_CONFIG = {
  customer: { email: "customer@kirana.local", portal: "/orders" },
  seller: { email: "seller@kirana.local", portal: "/seller" },
  partner: { email: "partner@kirana.local", portal: "/partner" },
  admin: { email: "admin@kirana.local", portal: "/admin" },
} as const;

type SingleRole = keyof typeof ROLE_CONFIG;

async function loginRole(api: string, role: SingleRole, password: string) {
  const { email, portal } = ROLE_CONFIG[role];
  const authRes = await fetch(new URL("/auth/login", api), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  if (!authRes.ok) {
    throw new Error(`Demo sign-in failed for ${role} (HTTP ${authRes.status})`);
  }
  const authBody = await authRes.json();
  const accessRes = await fetch(new URL("/session/portals", api), {
    headers: { Authorization: `Bearer ${authBody.access_token}` },
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  if (!accessRes.ok) {
    throw new Error(`Could not verify portal access for ${role}`);
  }
  const { portals } = await accessRes.json();
  if (!Array.isArray(portals) || !portals.includes(portal)) {
    throw new Error(`Demo account for ${role} lacks access to ${portal}`);
  }
  return {
    cookieName: portalCookie(portal),
    token: authBody.access_token as string,
    maxAge: authBody.expires_in as number,
    portal,
  };
}

export async function POST(request: Request) {
  if (process.env.NEXT_PUBLIC_DEMO_MODE !== "true") {
    return NextResponse.json({ detail: "Demo mode is disabled" }, { status: 404 });
  }
  const api = process.env.API_URL;
  if (!api) {
    return NextResponse.json({ detail: "API_URL is not configured" }, { status: 503 });
  }
  const body = await request.json().catch(() => null);
  const role = body?.role;
  if (role !== "all" && !(typeof role === "string" && role in ROLE_CONFIG)) {
    return NextResponse.json({ detail: "Invalid demo role" }, { status: 422 });
  }

  const password = process.env.DEMO_SEED_PASSWORD ?? "Password123!";
  const rolesToLogin: SingleRole[] =
    role === "all" ? ["customer", "seller", "partner", "admin"] : [role as SingleRole];

  try {
    const results = await Promise.all(rolesToLogin.map((r) => loginRole(api, r, password)));
    const redirectTo = role === "all" ? "/orders" : ROLE_CONFIG[role as SingleRole].portal;
    const response = NextResponse.json({ ok: true, role, redirectTo });
    for (const item of results) {
      response.cookies.set(item.cookieName, item.token, {
        ...sessionCookie,
        maxAge: item.maxAge,
      });
    }
    return response;
  } catch (failure) {
    const detail = failure instanceof Error ? failure.message : "Demo sign-in failed";
    return NextResponse.json({ detail }, { status: 502 });
  }
}
