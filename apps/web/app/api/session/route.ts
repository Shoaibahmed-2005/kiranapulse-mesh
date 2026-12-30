import { createHash, randomBytes } from "node:crypto";
import { NextResponse } from "next/server";
import { cognito, portal, sessionCookie } from "./settings";

export function GET(request: Request) {
  const destination = portal(new URL(request.url).searchParams.get("returnTo"));
  const config = cognito();
  if (!config) {
    const origin = process.env.APP_ORIGIN ?? new URL(request.url).origin;
    const login = new URL("/login", origin);
    login.searchParams.set("returnTo", destination);
    return NextResponse.redirect(login);
  }
  const state = randomBytes(32).toString("base64url");
  const verifier = randomBytes(32).toString("base64url");
  // Clear the Cognito SSO cookie before asking for this portal's identity.
  // Existing app sessions are independent and remain available in other tabs.
  const login = new URL("/logout", config.domain);
  login.search = new URLSearchParams({
    response_type: "code", client_id: config.clientId, redirect_uri: config.callback,
    scope: "openid", state, code_challenge_method: "S256",
    code_challenge: createHash("sha256").update(verifier).digest("base64url"),
  }).toString();
  const response = NextResponse.redirect(login);
  response.cookies.set(`kp_oauth_${state}`, [verifier, destination].join("."), { ...sessionCookie, maxAge: 600 });
  return response;
}
