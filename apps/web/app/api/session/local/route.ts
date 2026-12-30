import { NextResponse } from "next/server";
import { portal, portalCookie, sessionCookie } from "../settings";

export async function POST(request: Request) {
  const api = process.env.API_URL;
  if (!api) {
    return NextResponse.json({ detail: "Authentication service is not configured" }, { status: 503 });
  }
  const body = await request.json().catch(() => null);
  const email = typeof body?.email === "string" ? body.email.trim() : "";
  const password = typeof body?.password === "string" ? body.password : "";
  const mode = body?.mode === "signup" ? "signup" : "login";
  const requested = portal(typeof body?.returnTo === "string" ? body.returnTo : null);

  if (!email || !password) {
    return NextResponse.json({ detail: "Enter both email and password" }, { status: 422 });
  }

  try {
    const authRes = await fetch(new URL(`/auth/${mode}`, api), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    const authBody = await authRes.json().catch(() => ({}));
    if (!authRes.ok) {
      return NextResponse.json(
        { detail: typeof authBody?.detail === "string" ? authBody.detail : "Sign-in failed" },
        { status: authRes.status },
      );
    }
    if (
      typeof authBody.access_token !== "string" ||
      !Number.isInteger(authBody.expires_in) ||
      authBody.expires_in <= 0
    ) {
      return NextResponse.json({ detail: "Invalid sign-in response" }, { status: 502 });
    }

    const accessRes = await fetch(new URL("/session/portals", api), {
      headers: { Authorization: `Bearer ${authBody.access_token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!accessRes.ok) {
      return NextResponse.json({ detail: "Could not verify portal access" }, { status: 502 });
    }
    const { portals } = await accessRes.json();
    if (!Array.isArray(portals) || !portals.includes(requested)) {
      return NextResponse.json(
        { detail: `This account does not have access to ${requested}.` },
        { status: 403 },
      );
    }

    const response = NextResponse.json({ redirectTo: requested });
    response.cookies.set(portalCookie(requested), authBody.access_token, {
      ...sessionCookie,
      maxAge: authBody.expires_in,
    });
    return response;
  } catch {
    return NextResponse.json({ detail: "Authentication service is unavailable" }, { status: 503 });
  }
}
