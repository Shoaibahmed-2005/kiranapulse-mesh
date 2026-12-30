import type { Metadata } from "next";
import { cookies } from "next/headers";

export const metadata: Metadata = {
  title: "KiranaPulse | Platform admin",
};
import { ArrowDownToLine, ClipboardList, Coins, Network, PackageCheck, Receipt, Users } from "lucide-react";
import { OperationsShell } from "../operations-shell";
import { portalCookie } from "../api/session/settings";
import { orderStatus, type Order } from "../mesh-client";
import { MembershipsPanel } from "./memberships-panel";

type Summary = {
  customers: number;
  stores: number;
  orders: number;
  completed_orders: number;
  cancelled_orders: number;
  accepted_relays: number;
  active_offers: number;
  sourcing_orders: number;
  fulfillment_orders: number;
  test_earnings_paise: number;
  captured_sales_paise: number;
  daily_orders: { day: string; placed: number; completed: number }[];
  recent_customers: { customer_id: string; orders: number; completed_orders: number; last_order_at: string }[];
  recent_orders: { reference: string; store: string; status: Order["status"]; fulfillment: string;
    total_paise: number; created_at: string; test_paid: boolean }[];
};

const money = (paise: number) => new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR",
}).format(paise / 100);
const date = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "Asia/Kolkata" });
const weekday = new Intl.DateTimeFormat("en-IN", { weekday: "short", timeZone: "Asia/Kolkata" });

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

export default async function AdminPage({ searchParams }: { searchParams: Promise<{ signin?: string }> }) {
  const { signin } = await searchParams;
  const token = (await cookies()).get(portalCookie("/admin"))?.value;
  const { summary, message } = token ? await loadSummary(token) : { message: "Sign in to continue." };
  const peak = Math.max(1, ...(summary?.daily_orders.map((point) => point.placed) ?? []));
  return <OperationsShell path="/admin" title="Operations overview"
    description="Monitor orders, partner activity and test commission across the KiranaPulse network."
    signedIn={Boolean(token)} showAdminNavigation={Boolean(summary)}>
    {signin === "forbidden" && <p className="ops-notice" role="alert">This account does not have admin access. Sign in with your platform admin account.</p>}
    {signin === "failed" && <p className="ops-notice" role="alert">Admin sign-in could not be completed. Try again.</p>}
    {!summary ? <section className="workspace-card sign-in"><p>{message}</p>
      <a className="primary" href="/api/session?returnTo=%2Fadmin">Continue to admin sign-in</a></section> : <>
      <dl className="ops-metrics">
        {([["Orders", summary.orders, ClipboardList], ["Completed", summary.completed_orders, PackageCheck],
          ["Customers", summary.customers, Users], ["Captured test sales", money(summary.captured_sales_paise), Receipt],
          ["Accepted relays", summary.accepted_relays, Network],
          ["Test commission", money(summary.test_earnings_paise), Coins]] as const)
          .map(([label, total, Icon]) => <div key={label}><dt><Icon size={17} /> {label}</dt><dd>{total}</dd></div>)}
      </dl>
      <div className="ops-admin-grid">
        <section className="workspace-card" id="order-activity">
          <h2>Order activity</h2>
          <p className="ops-hint">Last 7 days, India time. Completed counts show orders placed that day that are now complete.</p>
          <p className="ops-chart-key"><span>Placed</span><span>Completed</span></p>
          <ul className="ops-chart" aria-label="Daily orders">
            {summary.daily_orders.map(({ day, placed, completed }) => (
              <li key={day} aria-label={day + " · " + placed + " placed, " + completed + " completed"}>
                <div className="ops-chart-track" aria-hidden="true">
                  <div style={{ height: (placed / peak * 100) + "%" }} />
                  <div style={{ height: (completed / peak * 100) + "%" }} />
                </div>
                <strong>{placed} / {completed}</strong><small>{weekday.format(new Date(day))}</small>
              </li>
            ))}
          </ul>
        </section>
        <section className="workspace-card">
          <h2>Fulfillment stages</h2>
          <ol className="ops-flow" aria-label="Current orders by fulfillment stage">
            <li><span>Checking partner stock</span><strong>{summary.sourcing_orders}</strong></li>
            <li><span>In fulfillment</span><strong>{summary.fulfillment_orders}</strong></li>
            <li><span>Completed</span><strong>{summary.completed_orders}</strong></li>
          </ol>
          <dl className="ops-queue"><div><dt>Active partner offers</dt><dd>{summary.active_offers}</dd></div>
            <div><dt>Cancelled orders</dt><dd>{summary.cancelled_orders}</dd></div></dl>
        </section>
        <section className="workspace-card" id="recent-orders">
          <h2>Recent orders</h2>
          {summary.recent_orders.length ? <div className="ops-table-scroll"><table className="ops-table">
            <thead><tr><th>Order</th><th>Store</th><th>Status</th><th>Payment</th><th>Total</th></tr></thead>
            <tbody>{summary.recent_orders.map((order) => <tr key={order.reference}>
              <td><strong>#{order.reference}</strong><small>{date.format(new Date(order.created_at))}</small></td>
              <td>{order.store}<small>{order.fulfillment === "pickup" ? "Pickup" : "Delivery"}</small></td>
              <td><span className={`ops-badge ${order.status === "completed" ? "badge-completed" : order.status === "cancelled" ? "badge-cancelled" : "badge-pending"}`}>{orderStatus[order.status]}</span></td>
              <td>{order.test_paid ? "Test paid" : "Unpaid"}</td><td>{money(order.total_paise)}</td>
            </tr>)}</tbody>
          </table></div> : <p className="ops-hint">New orders will appear here.</p>}
        </section>
          <section className="workspace-card" id="exports">
            <h2>Export centre</h2>
            <div className="ops-export">
              {([["orders", "Orders"], ["customers", "Customers"], ["selling-stores", "Selling stores"], ["partners", "Partners"]] as const)
                .map(([slug, label]) => <a className="ops-secondary" key={slug} href={`/api/mesh/admin/exports/${slug}`}>{label} CSV <ArrowDownToLine size={16} /></a>)}
            </div>
          </section>
        <section className="workspace-card" id="customers">
          <h2>Recent customers</h2>
          {summary.recent_customers.length ? <div className="ops-table-scroll"><table className="ops-table">
            <thead><tr><th>Customer ID</th><th>Orders</th><th>Completed</th><th>Last order</th></tr></thead>
            <tbody>{summary.recent_customers.map((customer) => <tr key={customer.customer_id}>
              <td>{customer.customer_id}</td><td>{customer.orders}</td><td>{customer.completed_orders}</td>
              <td>{date.format(new Date(customer.last_order_at))}</td>
            </tr>)}</tbody>
          </table></div> : <p className="ops-hint">Customers appear here after their first order.</p>}
        </section>
        <MembershipsPanel />
      </div>
    </>}
  </OperationsShell>;
}
