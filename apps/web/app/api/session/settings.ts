export function cognito() {
  const domain = process.env.COGNITO_DOMAIN;
  const clientId = process.env.COGNITO_CLIENT_ID;
  const origin = process.env.APP_ORIGIN;
  if (!domain || !clientId || !origin) return null;
  return { domain, clientId, origin, callback: new URL("/api/session/callback", origin).href };
}

export const sessionCookie = {
  httpOnly: true,
  secure: process.env.SECURE_COOKIES === "true" || process.env.NODE_ENV === "production",
  sameSite: "lax",
  path: "/",
} as const;

export function portal(value: string | null | undefined) {
  return value && ["/orders", "/seller", "/partner", "/admin"].includes(value) ? value : "/orders";
}

export function portalCookie(destination: string) {
  return `kp_session_${portal(destination).slice(1)}`;
}
