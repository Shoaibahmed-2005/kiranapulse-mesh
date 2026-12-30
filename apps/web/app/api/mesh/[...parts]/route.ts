import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { portalCookie } from "../../session/settings";

const id = "[0-9a-f-]{36}";
const allowed = {
  GET: new RegExp(`^(orders(/${id})?|merchant/(orders|settlement)|partner/offers|admin/(summary|memberships|exports/(customers|selling-stores|partners|orders)))$`, "i"),
  POST: new RegExp(`^(orders|orders/${id}/(cancel|payment(/verify)?)|merchant/orders/${id}/(source|fulfillment/(ready|complete))|partner/offers/${id}/decision|admin/memberships(/revoke)?)$`, "i"),
};

async function proxy(request: Request, { params }: { params: Promise<{ parts: string[] }> }) {
  const path = (await params).parts.join("/");
  if (!allowed[request.method as keyof typeof allowed]?.test(path)) {
    return NextResponse.json({ detail: "Route not found" }, { status: 404 });
  }
  const partnerSettlement = path === "merchant/settlement" &&
    new URL(request.url).searchParams.get("portal") === "partner";
  const destination = path.startsWith("admin/") ? "/admin" :
    path.startsWith("partner/") || partnerSettlement ? "/partner" :
    path.startsWith("merchant/") ? "/seller" : "/orders";
  const token = (await cookies()).get(portalCookie(destination))?.value;
  if (!token) return NextResponse.json({ detail: "Sign in first" }, { status: 401 });
  const base = process.env.API_URL;
  if (!base) return NextResponse.json({ detail: "Order service is not configured" }, { status: 503 });

  try {
    const upstream = new URL(`/${path}`, base);
    if (partnerSettlement) upstream.searchParams.set("role", "partner");
    const result = await fetch(upstream, {
      method: request.method,
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: request.method === "POST" ? await request.text() : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    const headers = new Headers({
      "Content-Type": result.headers.get("Content-Type") ?? "application/json",
      "Cache-Control": "no-store",
    });
    const attachment = result.headers.get("Content-Disposition");
    if (attachment) headers.set("Content-Disposition", attachment);
    return new NextResponse(await result.text(), {
      status: result.status,
      headers,
    });
  } catch {
    return NextResponse.json({ detail: "Order service is unavailable" }, { status: 503 });
  }
}

export { proxy as GET, proxy as POST };
