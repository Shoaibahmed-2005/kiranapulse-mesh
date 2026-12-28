import { NextResponse } from "next/server";
import { cognito, portal, portalCookie } from "../settings";

export async function POST(request: Request) {
  const config = cognito();
  if (!config) return NextResponse.json({ detail: "Cognito sign-in is not configured" }, { status: 503 });
  const fields = await request.formData().catch(() => null);
  const destination = portal(fields?.get("returnTo")?.toString());
  const response = NextResponse.redirect(new URL(destination, config.origin), 303);
  response.cookies.delete(portalCookie(destination));
  return response;
}
