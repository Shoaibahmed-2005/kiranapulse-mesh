import { NextResponse } from "next/server";
import { cognito } from "../settings";

export function POST() {
  const config = cognito();
  if (!config) return NextResponse.json({ detail: "Cognito sign-in is not configured" }, { status: 503 });
  const logout = new URL("/logout", config.domain);
  logout.search = new URLSearchParams({
    client_id: config.clientId, logout_uri: new URL("/workspace", config.origin).href,
  }).toString();
  const response = NextResponse.redirect(logout, 303);
  response.cookies.delete("kp_session");
  response.cookies.delete("kp_oauth");
  return response;
}
