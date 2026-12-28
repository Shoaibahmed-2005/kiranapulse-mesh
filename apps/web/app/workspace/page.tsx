"use client";

import { FormEvent, useEffect, useState } from "react";
import { api, Order, orderStatus } from "../mesh-client";
import { Wordmark } from "../wordmark";

const views = {
  customer: { label: "My orders", endpoint: "orders" },
  seller: { label: "Selling shop", endpoint: "merchant/orders" },
  partner: { label: "Partner offers", endpoint: "partner/offers" },
} as const;

type View = keyof typeof views;
type Offer = { id: string; sku: string; name: string; quantity: number; expires_at: string; selling_store: string };

export default function Workspace() {
  const [view, setView] = useState<View>("customer");
  const [orders, setOrders] = useState<Order[]>([]);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);
  const [refresh, setRefresh] = useState(0);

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
        if (active) setError("");
      } catch (failure) {
        if (!active) return;
        setOrders([]);
        setOffers([]);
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
        result.status === "expired" ? "This offer expired." : "Workspace updated.");
      setRefresh((value) => value + 1);
    } catch (failure) {
      setNotice(failure instanceof Error ? failure.message : "Couldn't save the change");
    } finally {
      setPending(false);
    }
  }

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    await change("/api/session", "POST", { email: fields.get("email"), password: fields.get("password") });
  }

  const query = search.trim().toLowerCase();
  const shownOrders = orders.filter((order) => [order.id, order.status, ...order.items.map((item) => item.name)]
    .some((value) => value.toLowerCase().includes(query)));
  const shownOffers = offers.filter((offer) => [offer.name, offer.sku, offer.selling_store]
    .some((value) => value.toLowerCase().includes(query)));

  return <main className="wrap workspace">
    <header className="workspace-heading"><a href="/" aria-label="Return to grocery storefront"><Wordmark /></a>
      <button className="add" disabled={pending} onClick={() => change("/api/session", "DELETE")}>Sign out</button></header>
    <h1>{views[view].label}</h1>
    <nav className="filters" aria-label="Order workspaces">
      {(Object.keys(views) as View[]).map((key) => <button key={key} aria-pressed={view === key}
        onClick={() => { setView(key); setOrders([]); setOffers([]); setNotice(""); }}>{views[key].label}</button>)}
    </nav>
    {error === "Sign in first" || error === "Session is invalid or expired" ?
      <form className="workspace-card sign-in" onSubmit={signIn}>
        <h2>Sign in</h2>
        <label>Email <input type="email" name="email" required autoComplete="username" /></label>
        <label>Password <input type="password" name="password" required autoComplete="current-password" /></label>
        <button className="primary" disabled={pending}>Sign in</button>
      </form> : error ? <p role="alert">{error}</p> : <>
        <label className="search"><span>Search</span><input value={search} onChange={(event) => setSearch(event.target.value)}
          placeholder={view === "partner" ? "SKU or shop" : "Order or product"} /></label>
        {view === "partner" ? shownOffers.map((offer) => <article className="workspace-card" key={offer.id}>
          <small>{offer.selling_store} · Respond by {new Date(offer.expires_at).toLocaleTimeString()}</small>
          <h2>{offer.name}</h2><p>{offer.quantity} pack(s) · {offer.sku}</p>
          <form className="workspace-actions" onSubmit={(event) => {
            event.preventDefault();
            const verified_sku = new FormData(event.currentTarget).get("sku");
            void change(`/api/mesh/partner/offers/${offer.id}/decision`, "POST", { action: "accept", verified_sku });
          }}>
            <label>Packet SKU <input name="sku" required /></label>
            <button className="primary" disabled={pending}>Confirm stock</button>
            <button className="add" type="button" disabled={pending} onClick={() =>
              change(`/api/mesh/partner/offers/${offer.id}/decision`, "POST", { action: "decline" })}>Decline</button>
          </form>
        </article>) : shownOrders.map((order) => <article className="workspace-card" key={order.id}>
          <small>Order {order.id.slice(0, 8)} · {order.fulfillment === "pickup" ? "Shop pickup" : "Shop delivery"}</small>
          <h2>{orderStatus[order.status]}</h2>
          <ul>{order.items.map((item) => <li key={item.sku}>{item.quantity} × {item.name}{!item.reserved && order.status === "sourcing" ? " · Checking stock" : ""}</li>)}</ul>
          {view === "seller" && order.status === "sourcing" && <button className="primary" disabled={pending}
            onClick={() => change(`/api/mesh/merchant/orders/${order.id}/source`)}>Request partner stock</button>}
          {view === "seller" && (order.status === "ready" || order.status === "confirmed") && <button className="primary" disabled={pending}
            onClick={() => change(`/api/mesh/merchant/orders/${order.id}/fulfillment/${order.status === "confirmed" && order.fulfillment === "pickup" ? "ready" : "complete"}`)}>
            {order.status === "ready" ? "Mark collected" : order.fulfillment === "pickup" ? "Mark ready for pickup" : "Mark delivered"}
          </button>}
          {view === "customer" && ["sourcing", "confirmed"].includes(order.status) && <button className="add" disabled={pending}
            onClick={() => change(`/api/mesh/orders/${order.id}/cancel`)}>Cancel order</button>}
        </article>)}
        {(view === "partner" ? shownOffers.length === 0 : shownOrders.length === 0) && <p className="empty">No matching {view === "partner" ? "offers" : "orders"}.</p>}
      </>}
    {notice && <p role="status">{notice}</p>}
  </main>;
}
