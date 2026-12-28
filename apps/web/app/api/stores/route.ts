import { NextResponse } from "next/server";

export async function GET(request: Request) {
  const base = process.env.API_URL;
  if (!base) return NextResponse.json({ detail: "Store discovery is unavailable" }, { status: 503 });
  const { searchParams } = new URL(request.url);
  const target = new URL("/stores", base);
  for (const field of ["lat", "lng", "radius_m"]) {
    const value = searchParams.get(field);
    if (value !== null) target.searchParams.set(field, value);
  }
  try {
    const result = await fetch(target, { cache: "no-store", signal: AbortSignal.timeout(3000) });
    return new NextResponse(await result.text(), {
      status: result.status,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json({ detail: "Store discovery is unavailable" }, { status: 503 });
  }
}
