"use client";

import { useEffect, useState } from "react";
import Script from "next/script";
import { api, Order, orderStatus } from "../mesh-client";
import { ClipboardList, Network, Search, ShoppingBag } from "lucide-react";
import { OperationsShell } from "../operations-shell";

const views = {
  customer: { label: "My orders", endpoint: "orders", path: "/orders", description: "Track your groceries from checkout to pickup or delivery." },
  seller: { label: "Selling shop", endpoint: "merchant/orders", path: "/seller", description: "Prepare orders, request missing stock, and update fulfillment." },
  partner: { label: "Partner offers", endpoint: "partner/offers", path: "/partner", description: "Respond to nearby shops and review your settlement." },
} as const;

const productImages: Record<string, string> = {
  "aashirvaad-atta-1kg": "/groceries/atta.webp",
  "ponni-rice-1kg": "/groceries/rice.webp",
};

type View = keyof typeof views;
type Offer = { id: string; sku: string; name: string; quantity: number; expires_at: string; selling_store: string };
type Settlement = { week: string; store: string; counterparty: string; net_paise: number };
type RazorpayOptions = {
  key: string; order_id: string; amount: number; currency: string; name: string;
  handler: (proof: Record<string, string>) => void;
};
declare global {
  interface Window {
    Razorpay?: new (options: RazorpayOptions) => { open(): void };
  }
}

export default function Workspace({ view, signInResult }: { view: View; signInResult?: string }) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [settlement, setSettlement] = useState<Settlement[]>([]);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<"all" | "sourcing" | "fulfillment" | "completed">("all");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [paymentProof, setPaymentProof] = useState<{ orderId: string; proof: Record<string, string> } | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const path = `/api/mesh/${views[view].endpoint}`;
        if (view === "partner") {
          const result = await api<Offer[]>(path);
          if (active) setOffers(result);
        } else {
          const result = await api<Order[]>(path);
          if (active) setOrders(result);
        }
        if (view !== "customer") {
          const balances = await api<Settlement[]>(`/api/mesh/merchant/settlement?portal=${view}`);
          if (active) setSettlement(balances);
        }
        if (active) setError("");
      } catch (failure) {
        if (!active) return;
        setOrders([]);
        setOffers([]);
        setSettlement([]);
        setError(failure instanceof Error ? failure.message : "Couldn't load the workspace");
      }
    }
    void load();
    const timer = setInterval(load, 5000);
    return () => { active = false; clearInterval(timer); };
  }, [view, refresh]);

  async function change(path: string, method = "POST", body?: unknown) {
    setPending(true);
    setNotice("");
    try {
      const result = await api<{ status?: string; attempts?: (string | null)[] }>(path, method, body);
      setNotice(result.attempts?.every((attempt) => attempt === null) ? "No eligible partner has stock." :
        result.status === "expired" ? "This offer expired. The next eligible partner will be tried." :
        result.attempts ? "Partner stock request is active." : "Workspace updated.");
      setRefresh((value) => value + 1);
    } catch (failure) {
      setNotice(failure instanceof Error ? failure.message : "Couldn't save the change");
    } finally {
      setPending(false);
    }
  }

  async function verifyPayment(orderId: string, proof: Record<string, string>) {
    setPaymentProof({ orderId, proof });
    setPending(true);
    try {
      await api(`/api/mesh/orders/${orderId}/payment/verify`, "POST", proof);
      setPaymentProof(null);
      setNotice("Test payment confirmed.");
      setRefresh((value) => value + 1);
    } catch (failure) {
      setNotice(failure instanceof Error ? failure.message : "Couldn't verify test payment");
    } finally {
      setPending(false);
    }
  }

  async function pay(orderId: string) {
    setPending(true);
    setNotice("");
    try {
      if (!window.Razorpay) throw new Error("Test checkout is still loading");
      const options = await api<Omit<RazorpayOptions, "name" | "handler">>(
        `/api/mesh/orders/${orderId}/payment`, "POST",
      );
      new window.Razorpay({
        ...options, name: "KiranaPulse test checkout",
        handler: (proof) => { void verifyPayment(orderId, proof); },
      }).open();
      setRefresh((value) => value + 1);
    } catch (failure) {
      setNotice(failure instanceof Error ? failure.message : "Couldn't open test checkout");
    } finally {
      setPending(false);
    }
  }

  const query = search.trim().toLowerCase();
  const shownOrders = orders.filter((order) => (filter === "all" ||
    (filter === "fulfillment" ? ["confirmed", "ready"].includes(order.status) : order.status === filter)) &&
    [order.id, order.status, ...order.items.map((item) => item.name)]
    .some((value) => value.toLowerCase().includes(query)));
  const shownOffers = offers.filter((offer) => [offer.name, offer.sku, offer.selling_store]
    .some((value) => value.toLowerCase().includes(query)));
  return <OperationsShell path={views[view].path} title={views[view].label}
    description={views[view].description} signedIn={error === "" || error?.startsWith("Sign in with an account") === true ||
      error?.startsWith("Use a customer account") === true}>
    {view === "customer" && <Script src="https://checkout.razorpay.com/v1/checkout.js" strategy="lazyOnload" />}
    {signInResult === "forbidden" && <p className="ops-notice" role="alert">This account does not have access to this workspace.</p>}
    {signInResult === "failed" && <p className="ops-notice" role="alert">Sign-in couldn’t be completed. Please try again.</p>}
    {notice && <p role="status" className="ops-notice">{notice}</p>}
    {error === null ? <p role="status">Loading your workspace…</p> :
      error === "Sign in first" || error === "Session is invalid or expired" ?
      <section className="workspace-card sign-in">
        <h2>Sign in</h2>
        <a className="primary" href={`/api/session?returnTo=${encodeURIComponent(views[view].path)}`}>Continue to secure sign-in</a>
      </section> : error ? <section className="workspace-card sign-in"><p role="alert">{error}</p>
        <a className="ops-secondary" href={`/api/session?returnTo=${encodeURIComponent(views[view].path)}`}>Switch account</a></section> : <>
        <div className="ops-section-heading">{view !== "customer" && <h2>{view === "partner" ? "Request inbox" : "Order queue"}</h2>}
        <label className="search"><Search size={16} /><input aria-label={view === "partner" ? "Search requests" : "Search orders"}
          value={search} onChange={(event) => setSearch(event.target.value)}
          placeholder={view === "partner" ? "SKU or shop" : "Order or product"} /></label>
        </div>
        {view === "seller" && <div className="ops-filters" aria-label="Filter orders by status">
          {([["all", "All orders"], ["sourcing", "Needs stock"], ["fulfillment", "In fulfillment"],
            ["completed", "Completed"]] as const).map(([value, label]) =>
              <button className="ops-secondary" key={value} aria-pressed={filter === value}
                onClick={() => setFilter(value)}>{label}</button>)}
        </div>}
        {view === "partner" ? shownOffers.map((offer) => <article className="workspace-card" key={offer.id}>
          <small>{offer.selling_store} · <span className="ops-badge ops-warning">Respond by {new Date(offer.expires_at).toLocaleTimeString()}</span></small>
          <h2>{offer.name}</h2><p>{offer.quantity} pack(s) · {offer.sku}</p>
          <form className="workspace-actions" onSubmit={(event) => {
            event.preventDefault();
            const fields = new FormData(event.currentTarget);
            const verified_sku = fields.get("sku");
            const unit_cost_paise = Math.round(Number(fields.get("cost")) * 100);
            void change(`/api/mesh/partner/offers/${offer.id}/decision`, "POST", { action: "accept", verified_sku, unit_cost_paise });
          }}>
            <label>Packet SKU <input name="sku" required /></label>
            <label>Wholesale cost per pack (₹) <input name="cost" type="number" min="0.01" step="0.01" required /></label>
            <button className="primary" disabled={pending}>Confirm stock</button>
            <button className="add" type="button" disabled={pending} onClick={() =>
              change(`/api/mesh/partner/offers/${offer.id}/decision`, "POST", { action: "decline" })}>Decline</button>
          </form>
        </article>) : shownOrders.map((order) => <article className="workspace-card" key={order.id}>
          <div className="ops-order-heading"><small>Order #{order.id.slice(0, 8)} · {order.fulfillment === "pickup" ? "Shop pickup" : "Shop delivery"}</small>
            <strong>{new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(order.total_paise / 100)}</strong></div>
          <h2><span className={`ops-badge ${order.status === "sourcing" ? "ops-warning" : ""}`}>{orderStatus[order.status]}</span></h2>
          {order.payment_status === "test_paid" && <p>Test payment confirmed</p>}
          <ul className="ops-items">{order.items.map((item) => <li key={item.sku}><span className="order-item">
            {view === "customer" && <span className="order-item-photo">{productImages[item.sku] ?
              <img src={productImages[item.sku]} alt="" /> : <ShoppingBag size={18} />}</span>}
            <span>{item.quantity} × {item.name}</span></span>
            {!item.reserved && order.status === "sourcing" && <span className="ops-badge ops-warning">Needs partner stock</span>}</li>)}</ul>
          {view === "seller" && ["confirmed", "ready"].includes(order.status) && order.payment_status !== "test_paid" &&
            <p className="ops-hint"><span className="ops-badge ops-warning">Awaiting payment</span> The customer needs to pay before you can fulfill this order.</p>}
          <div className="ops-card-actions">
          {view === "customer" && ["confirmed", "ready"].includes(order.status) && order.payment_status !== "test_paid" &&
            <button className="add" disabled={pending} onClick={() => paymentProof?.orderId === order.id
              ? verifyPayment(order.id, paymentProof.proof) : pay(order.id)}>
              {paymentProof?.orderId === order.id ? "Verify test payment again" : "Pay with Razorpay (test)"}
            </button>}
          {view === "seller" && order.status === "sourcing" && <button className="primary" disabled={pending}
            onClick={() => change(`/api/mesh/merchant/orders/${order.id}/source`)}>Request partner stock</button>}
          {view === "seller" && order.payment_status === "test_paid" && (order.status === "ready" || order.status === "confirmed") && <button className="primary" disabled={pending}
            onClick={() => change(`/api/mesh/merchant/orders/${order.id}/fulfillment/${order.status === "confirmed" && order.fulfillment === "pickup" ? "ready" : "complete"}`)}>
            {order.status === "ready" ? "Mark collected" : order.fulfillment === "pickup" ? "Mark ready for pickup" : "Mark delivered"}
          </button>}
          {view === "customer" && order.payment_status === "unpaid" && ["sourcing", "confirmed"].includes(order.status) && <button className="add" disabled={pending}
            onClick={() => change(`/api/mesh/orders/${order.id}/cancel`)}>Cancel order</button>}
          </div>
        </article>)}
        {(view === "partner" ? shownOffers.length === 0 : shownOrders.length === 0) && <section className="ops-empty">
          {view === "partner" ? <Network size={25} /> : <ClipboardList size={25} />}
          <h3>{query || filter !== "all" ? "No results" : view === "partner" ? "No active requests" : "No orders yet"}</h3>
          <p>{query || filter !== "all" ? "Try a different search or status." : view === "partner" ?
            "A request appears here when a selling shop asks your store for an out-of-stock item." :
            view === "seller" ? "New customer orders will appear here." : "Orders from the storefront will appear here."}</p>
          {query || filter !== "all" ? <button className="ops-secondary" onClick={() => { setSearch(""); setFilter("all"); }}>Clear filters</button> :
            view === "customer" && <a className="ops-secondary" href="/">Browse groceries</a>}
        </section>}
        {view !== "customer" && <section className="workspace-card">
          <h2>Weekly settlement</h2>
          {settlement.length === 0 ? <p className="ops-hint">No settlement entries yet. Balances appear after a partner item is fulfilled.</p> : <ul>{settlement.map((entry) => <li key={`${entry.week}/${entry.store}/${entry.counterparty}`}>
            {entry.week} · {entry.counterparty} · {entry.net_paise < 0 ? "Payable" : "Receivable"}{" "}
            {new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(Math.abs(entry.net_paise) / 100)}
          </li>)}</ul>}
        </section>}
      </>}
  </OperationsShell>;
}
