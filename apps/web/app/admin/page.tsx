import { cookies } from "next/headers";
import { ArrowDownToLine, ClipboardList, Coins, Network, PackageCheck, Store, Users } from "lucide-react";
import { OperationsShell } from "../operations-shell";
import { portalCookie } from "../api/session/settings";
import { orderStatus, type Order } from "../mesh-client";

type Summary = {
  customers: number;
  stores: number;
  orders: number;
  completed_orders: number;
  accepted_relays: number;
  active_offers: number;
  sourcing_orders: number;
  fulfillment_orders: number;
  test_earnings_paise: number;
  recent_orders: { reference: string; store: string; status: Order["status"]; fulfillment: string;
    total_paise: number; created_at: string; test_paid: boolean }[];
};

const money = (paise: number) => new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR",
}).format(paise / 100);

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
  return <OperationsShell path="/admin" title="Operations overview"
    description="Monitor orders, partner activity and test commission across the KiranaPulse network." signedIn={Boolean(token)}>
    {!summary ? <section className="workspace-card sign-in"><p>{message}</p>
      <a className="primary" href="/api/session?returnTo=%2Fadmin">Continue to admin sign-in</a></section> : <>
      <dl className="ops-metrics">
        {([["Orders", summary.orders, ClipboardList], ["Completed", summary.completed_orders, PackageCheck],
          ["Customers", summary.customers, Users], ["Stores", summary.stores, Store],
          ["Accepted relays", summary.accepted_relays, Network],
          ["Test commission", money(summary.test_earnings_paise), Coins]] as const)
          .map(([label, total, Icon]) => <div key={label}><dt><Icon size={17} /> {label}</dt><dd>{total}</dd></div>)}
      </dl>
      <div className="ops-admin-grid">
        <section className="workspace-card" id="recent-orders">
          <h2>Recent orders</h2>
          {summary.recent_orders.length ? <div className="ops-table-scroll"><table className="ops-table">
            <thead><tr><th>Order</th><th>Store</th><th>Status</th><th>Payment</th><th>Total</th></tr></thead>
            <tbody>{summary.recent_orders.map((order) => <tr key={order.reference}>
              <td><strong>#{order.reference}</strong><small>{new Intl.DateTimeFormat("en-IN", {
                dateStyle: "medium", timeZone: "Asia/Kolkata",
              }).format(new Date(order.created_at))}</small></td>
              <td>{order.store}<small>{order.fulfillment === "pickup" ? "Pickup" : "Delivery"}</small></td>
              <td><span className={`ops-badge ${order.status === "sourcing" ? "ops-warning" : ""}`}>{orderStatus[order.status]}</span></td>
              <td>{order.test_paid ? "Test paid" : "Unpaid"}</td><td>{money(order.total_paise)}</td>
            </tr>)}</tbody>
          </table></div> : <p className="ops-hint">New orders will appear here.</p>}
        </section>
        <div>
          <section className="workspace-card">
            <h2>Open work</h2>
            <dl className="ops-queue"><div><dt>Checking partner stock</dt><dd>{summary.sourcing_orders}</dd></div>
              <div><dt>Active partner offers</dt><dd>{summary.active_offers}</dd></div>
              <div><dt>In fulfillment</dt><dd>{summary.fulfillment_orders}</dd></div></dl>
          </section>
          <section className="workspace-card" id="exports">
            <h2>Export centre</h2>
            <div className="ops-export">
              {([["customers", "Customers"], ["selling-stores", "Selling stores"], ["partners", "Partners"]] as const)
                .map(([slug, label]) => <a className="ops-secondary" key={slug} href={`/api/mesh/admin/exports/${slug}`}>{label} CSV <ArrowDownToLine size={16} /></a>)}
            </div>
          </section>
        </div>
      </div>
    </>}
  </OperationsShell>;
}
