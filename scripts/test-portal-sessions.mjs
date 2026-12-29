import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:http";
import { setTimeout } from "node:timers/promises";

const summary = {
  customers: 0, stores: 0, orders: 0, completed_orders: 0, cancelled_orders: 0,
  accepted_relays: 0, active_offers: 0, sourcing_orders: 0, fulfillment_orders: 0,
  test_earnings_paise: 0, captured_sales_paise: 0, daily_orders: [], recent_orders: [], recent_customers: [],
};
const upstream = createServer(async (request, response) => {
  const role = request.headers.authorization?.replace("Bearer ", "");
  response.setHeader("Content-Type", "application/json");
  if (request.method === "POST" && request.url === "/oauth2/token") {
    let body = "";
    for await (const chunk of request) body += chunk;
    const code = new URLSearchParams(body).get("code");
    response.end(JSON.stringify({ access_token: code, expires_in: 300 }));
  } else if (request.url === "/session/portals") {
    response.end(JSON.stringify({ portals: ["/" + role] }));
  } else if (request.url === "/admin/summary" && role === "admin") {
    response.end(JSON.stringify(summary));
  } else {
    response.writeHead(403).end("{}");
  }
});
upstream.listen(0, "127.0.0.1");
await once(upstream, "listening");

const fixture = "http://127.0.0.1:" + upstream.address().port;
const origin = "http://127.0.0.1:3492";
const server = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3492"], {
  cwd: new URL("../apps/web/", import.meta.url),
  env: { ...process.env, APP_ORIGIN: origin, API_URL: fixture, COGNITO_DOMAIN: fixture,
    COGNITO_CLIENT_ID: "fixture", SECURE_COOKIES: "false" },
  stdio: "inherit",
});
const stopped = once(server, "exit");
const cookies = new Map();

async function request(path, options) {
  const cookie = [...cookies].map(([name, value]) => name + "=" + value).join("; ");
  const response = await fetch(origin + path, { redirect: "manual", headers: { Cookie: cookie }, ...options });
  for (const header of response.headers.getSetCookie()) {
    const [first] = header.split(";");
    const [name, value] = first.split("=");
    if (value) cookies.set(name, value);
    else cookies.delete(name);
  }
  return response;
}

async function signIn(portal, account) {
  const entry = await request("/api/session?returnTo=" + encodeURIComponent(portal));
  const state = new URL(entry.headers.get("Location")).searchParams.get("state");
  const response = await request("/api/session/callback?" + new URLSearchParams({ state, code: account }));
  return new URL(response.headers.get("Location"));
}

try {
  for (let attempt = 0; attempt < 40; attempt++) {
    try {
      if ((await request("/admin")).ok) break;
    } catch (error) {
      if (attempt === 39 || server.exitCode !== null) throw error;
    }
    await setTimeout(250);
  }
  const denied = await signIn("/admin", "partner");
  assert.equal(denied.pathname, "/admin");
  assert.equal(denied.searchParams.get("signin"), "forbidden");
  assert.equal(cookies.has("kp_session_partner"), false);
  assert.equal(cookies.has("kp_session_admin"), false);

  assert.equal((await signIn("/partner", "partner")).pathname, "/partner");
  assert.equal((await signIn("/admin", "admin")).pathname, "/admin");
  assert.equal((await signIn("/admin", "partner")).searchParams.get("signin"), "forbidden");
  assert.equal(cookies.get("kp_session_admin"), "admin");
  assert.equal(cookies.get("kp_session_partner"), "partner");

  const admin = await (await request("/admin")).text();
  assert.match(admin, /Order activity/);
  assert.match(admin, /Recent customers/);
  assert.doesNotMatch(admin, /Request inbox/);
  const logout = await request("/api/session/logout", {
    method: "POST", body: new URLSearchParams({ returnTo: "/partner" }),
  });
  assert.equal(logout.status, 303);
  assert.equal(cookies.has("kp_session_partner"), false);
  assert.equal((await request("/api/mesh/partner/offers")).status, 401);
  assert.equal((await request("/api/mesh/admin/summary")).status, 200);
  console.log("PASS: wrong-role rejection, separate admin dashboard and independent partner sign-out");
} finally {
  server.kill();
  await stopped;
  upstream.close();
}
