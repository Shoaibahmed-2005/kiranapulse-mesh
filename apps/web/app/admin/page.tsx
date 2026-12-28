import { cookies } from "next/headers";
import { Wordmark } from "../wordmark";
import { portalCookie } from "../api/session/settings";

type Summary = {
  customers: number;
  stores: number;
  orders: number;
  completed_orders: number;
  accepted_relays: number;
  test_earnings_paise: number;
};

async function loadSummary(token: string): Promise<{ summary?: Summary; message?: string }> {
  try {
    const base = process.env.API_URL;
    if (!base) return { message: "Admin service is unavailable." };
    const result = await fetch(new URL("/admin/summary", base), {
      headers: { Authorization: `Bearer ${token}` }, cache: "no-store", signal: AbortSignal.timeout(5000),
    });
    if (!result.ok) {
      return { message: result.status === 403 ? "Platform admin access required." :
        result.status === 401 ? "Sign in again to continue." : "Admin service is unavailable." };
    }
    return { summary: await result.json() };
  } catch {
    return { message: "Admin service is unavailable." };
  }
}

export default async function AdminPage() {
  const token = (await cookies()).get(portalCookie("/admin"))?.value;
  const { summary, message } = token ? await loadSummary(token) : { message: "Sign in to continue." };
  return <main className="wrap workspace">
    <header className="workspace-heading"><a href="/" aria-label="Return to storefront"><Wordmark /></a>
      {token && <form method="post" action="/api/session/logout"><input name="returnTo" type="hidden" value="/admin" /><button className="add">Sign out</button></form>}</header>
    <h1>Platform activity</h1>
    {!summary ? <section className="workspace-card sign-in"><p>{message}</p>
      <a className="primary" href="/api/session?returnTo=%2Fadmin">Continue to admin sign-in</a></section> : <>
      <dl className="admin-metrics">
        {([["Customers", summary.customers], ["Stores", summary.stores], ["Orders", summary.orders],
          ["Completed orders", summary.completed_orders], ["Accepted relays", summary.accepted_relays],
          ["Test commission", new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(summary.test_earnings_paise / 100)]] as const)
          .map(([label, total]) => <div className="workspace-card" key={label}><dt>{label}</dt><dd>{total}</dd></div>)}
      </dl>
      <section className="workspace-card">
        <h2>Export data</h2>
        <div className="workspace-actions">
          <a className="add" href="/api/mesh/admin/exports/customers">Customers CSV</a>
          <a className="add" href="/api/mesh/admin/exports/selling-stores">Selling stores CSV</a>
          <a className="add" href="/api/mesh/admin/exports/partners">Partners CSV</a>
        </div>
      </section>
    </>}
  </main>;
}
