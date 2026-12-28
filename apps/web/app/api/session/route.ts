import { createHash, randomBytes } from "node:crypto";
import { NextResponse } from "next/server";
import { cognito, portal, sessionCookie } from "./settings";

export function GET(request: Request) {
  const config = cognito();
  if (!config) return NextResponse.json({ detail: "Cognito sign-in is not configured" }, { status: 503 });
  const state = randomBytes(32).toString("base64url");
  const verifier = randomBytes(32).toString("base64url");
  const authorize = new URL("/oauth2/authorize", config.domain);
  authorize.search = new URLSearchParams({
    response_type: "code", client_id: config.clientId, redirect_uri: config.callback,
    scope: "openid", state, code_challenge_method: "S256",
    code_challenge: createHash("sha256").update(verifier).digest("base64url"),
  }).toString();
  const response = NextResponse.redirect(authorize);
  const destination = portal(new URL(request.url).searchParams.get("returnTo"));
  response.cookies.set("kp_oauth", [state, verifier, destination].join("."), { ...sessionCookie, maxAge: 600 });
  return response;
}
