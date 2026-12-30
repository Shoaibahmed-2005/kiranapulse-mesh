import { NextResponse } from "next/server";
import { cognito, portal, portalCookie } from "../settings";

export async function POST(request: Request) {
  const config = cognito();
  const origin = config?.origin ?? process.env.APP_ORIGIN ?? new URL(request.url).origin;
  const fields = await request.formData().catch(() => null);
  const destination = portal(fields?.get("returnTo")?.toString());
  const response = NextResponse.redirect(new URL(destination, origin), 303);
  response.cookies.delete(portalCookie(destination));
  return response;
}
