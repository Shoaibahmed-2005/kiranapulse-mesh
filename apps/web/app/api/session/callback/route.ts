import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { cognito, portal, sessionCookie } from "../settings";

export async function GET(request: Request) {
  const config = cognito();
  if (!config) return NextResponse.json({ detail: "Cognito sign-in is not configured" }, { status: 503 });
  const { searchParams } = new URL(request.url);
  const code = searchParams.get("code");
  const state = searchParams.get("state");
  const [expected, verifier, destination] = ((await cookies()).get("kp_oauth")?.value ?? "").split(".");
  const finish = (error = false) => {
    const location = new URL(portal(destination), config.origin);
    if (error) location.searchParams.set("signin", "failed");
    const response = NextResponse.redirect(location);
    response.cookies.delete("kp_oauth");
    return response;
  };
  if (!code || !state || state !== expected || !verifier) return finish(true);
  try {
    const token = await fetch(new URL("/oauth2/token", config.domain), {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "authorization_code", client_id: config.clientId,
        redirect_uri: config.callback, code_verifier: verifier, code,
      }),
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!token.ok) return finish(true);
    const session = await token.json();
    if (typeof session.access_token !== "string" ||
        !Number.isInteger(session.expires_in) || session.expires_in <= 0) return finish(true);
    const response = finish();
    response.cookies.set("kp_session", session.access_token, { ...sessionCookie, maxAge: session.expires_in });
    return response;
  } catch {
    return finish(true);
  }
}
