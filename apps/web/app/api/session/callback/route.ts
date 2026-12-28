import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { cognito, portal, portalCookie, sessionCookie } from "../settings";

export async function GET(request: Request) {
  const config = cognito();
  if (!config) return NextResponse.json({ detail: "Cognito sign-in is not configured" }, { status: 503 });
  const { searchParams } = new URL(request.url);
  const code = searchParams.get("code");
  const state = searchParams.get("state");
  const transactionCookie = state && /^[A-Za-z0-9_-]{43}$/.test(state) ? `kp_oauth_${state}` : null;
  const [verifier, destination] = (transactionCookie ?
    (await cookies()).get(transactionCookie)?.value ?? "" : "").split(".");
  const finish = (error = false, target = portal(destination)) => {
    const location = new URL(target, config.origin);
    if (error) location.searchParams.set("signin", "failed");
    const response = NextResponse.redirect(location);
    if (transactionCookie) response.cookies.delete(transactionCookie);
    return response;
  };
  if (!code || !verifier) return finish(true);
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
    const api = process.env.API_URL;
    if (!api) return finish(true);
    const access = await fetch(new URL("/session/portals", api), {
      headers: { Authorization: `Bearer ${session.access_token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!access.ok) return finish(true);
    const { portals } = await access.json();
    if (!Array.isArray(portals)) return finish(true);
    const allowed = portals.filter((path) => typeof path === "string" && portal(path) === path);
    const requested = portal(destination);
    const target = allowed.includes(requested) ? requested : allowed[0];
    if (!target) return finish(true);
    const response = finish(false, target);
    response.cookies.set(portalCookie(target), session.access_token, {
      ...sessionCookie, maxAge: session.expires_in,
    });
    return response;
  } catch {
    return finish(true);
  }
}
