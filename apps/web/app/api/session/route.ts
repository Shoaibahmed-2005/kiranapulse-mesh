import { NextResponse } from "next/server";

export async function POST(request: Request) {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_ANON_KEY;
  if (!url || !key) return NextResponse.json({ detail: "Sign-in is not configured" }, { status: 503 });

  const body = await request.json().catch(() => null);
  if (typeof body?.email !== "string" || typeof body?.password !== "string") {
    return NextResponse.json({ detail: "Enter your email and password" }, { status: 400 });
  }
  try {
    const result = await fetch(new URL("/auth/v1/token?grant_type=password", url), {
      method: "POST",
      headers: { apikey: key, "Content-Type": "application/json" },
      body: JSON.stringify({ email: body.email, password: body.password }),
      signal: AbortSignal.timeout(5000),
    });
    if (!result.ok) {
      return NextResponse.json({ detail: result.status >= 500 ? "Sign-in is unavailable" : "Sign-in was rejected" }, {
        status: result.status >= 500 ? 503 : result.status === 429 ? 429 : 401,
      });
    }
    const session = await result.json();
    const response = NextResponse.json({ ok: true });
    response.cookies.set("kp_session", session.access_token, {
      httpOnly: true, secure: process.env.SECURE_COOKIES === "true",
      sameSite: "lax", path: "/", maxAge: session.expires_in,
    });
    return response;
  } catch {
    return NextResponse.json({ detail: "Sign-in is unavailable" }, { status: 503 });
  }
}

export function DELETE() {
  const response = NextResponse.json({ ok: true });
  response.cookies.delete("kp_session");
  return response;
}
