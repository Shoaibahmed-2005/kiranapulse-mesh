"use client";

import { ArrowDown, ArrowRight, Boxes, Carrot, ChevronDown, CircleHelp, MapPin, Milk, Minus, Plus, Search, ShoppingBag, Sprout, Store, Wheat, X } from "lucide-react";
import { useRef, useState } from "react";
import { Wordmark } from "./wordmark";
import { api, type Order } from "./mesh-client";

export type Product = {
  sku: string;
  name: string;
  size?: string;
  category: string;
  price: number;
  image?: string;
  availability: "stock" | "relay";
};

const filters = [
  { name: "All", icon: Boxes },
  { name: "Pantry", icon: Wheat },
  { name: "Dairy", icon: Milk },
  { name: "Produce", icon: Carrot },
];

const rupees = (amount: number) => new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 2, minimumFractionDigits: 0,
}).format(amount);

export function Storefront({ store, products, preview }: { store: string; products: Product[]; preview: boolean }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [basket, setBasket] = useState<Record<string, number>>({});
  const [method, setMethod] = useState<"pickup" | "delivery">("pickup");
  const [placing, setPlacing] = useState(false);
  const [checkoutError, setCheckoutError] = useState("");
  const request = useRef<{ basket: string; id: string } | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const help = useRef<HTMLDialogElement>(null);
  const selection = products.filter((item) => basket[item.sku] > 0);
  const quantity = selection.reduce((sum, item) => sum + basket[item.sku], 0);
  const total = selection.reduce((sum, item) => sum + item.price * basket[item.sku], 0);
  const visible = products.filter((item) =>
    (category === "All" || item.category === category) &&
    [item.name, item.category, item.size, item.sku].some((part) => part?.toLowerCase().includes(query.trim().toLowerCase())),
  );

  function change(sku: string, amount: number) {
    setBasket((current) => ({ ...current, [sku]: Math.max(0, (current[sku] ?? 0) + amount) }));
  }

  async function placeOrder() {
    setPlacing(true);
    setCheckoutError("");
    const items = selection.map(({ sku }) => ({ sku, quantity: basket[sku] }));
    const snapshot = JSON.stringify({ method, items });
    if (request.current?.basket !== snapshot) {
      request.current = { basket: snapshot, id: crypto.randomUUID() };
    }
    try {
      await api<Order>("/api/mesh/orders", "POST", {
        items, fulfillment: method, request_id: request.current.id, store_slug: "senthil-stores",
      });
      window.location.assign("/workspace");
    } catch (error) {
      setCheckoutError(error instanceof Error ? error.message : "Checkout failed");
    } finally {
      setPlacing(false);
    }
  }

  return <>
    <header className="topbar">
      <div className="nav wrap">
        <a className="brand" href="#" aria-label="KiranaPulse home"><Wordmark /></a>
        <button className="location" type="button" onClick={() => help.current?.showModal()}><MapPin size={19} /><span><strong>{store}</strong><small>Triplicane, Chennai</small></span><ChevronDown size={15} /></button>
        <form className="search" role="search" onSubmit={(event) => { event.preventDefault(); document.getElementById("shelves")?.scrollIntoView(); }}>
          <Search size={20} /><input aria-label="Search groceries" placeholder="Search atta, rice, milk…" value={query} onChange={(event) => setQuery(event.target.value)} />
        </form>
        <button className="bag" onClick={() => dialog.current?.showModal()}><ShoppingBag size={18} /> <span>Basket</span> <b>{quantity}</b></button>
      </div>
    </header>
    <main className="wrap">
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow"><Store size={15} /> {store}</div>
          <h1>Good food.<br /><em>Close to home.</em></h1>
          <p>Get your everyday groceries from the store you know. If something runs out, we can check with a nearby partner.</p>
          <a href="#shelves" className="primary">Shop the shelves <ArrowDown size={17} /></a>
        </div>
      </section>
      <section className="shelves" id="shelves">
        <div className="shelf-heading"><div><p className="kicker">THE LOCAL SHELF</p><h2>Everyday essentials</h2></div><button className="text-button" onClick={() => help.current?.showModal()}><CircleHelp size={17} /> How partner stock works</button></div>
        <div className="filters" aria-label="Product categories">{filters.map(({ name, icon: Icon }) => <button key={name} aria-pressed={category === name} onClick={() => setCategory(name)}><Icon size={18} /> {name}</button>)}</div>
        {visible.length ? <div className="products">{visible.map((item) => <article className="product" key={item.sku}>
          <div className="product-image">{item.image ? <img src={item.image} alt="" /> : <ShoppingBag size={48} />}
            {item.availability === "relay" && <span className="relay">Partner stock check</span>}
          </div>
          <div className="product-info"><span className="size">{item.size ?? item.category}</span><h3>{item.name}</h3>
            <div className="product-bottom"><strong>{rupees(item.price)}</strong>{basket[item.sku] > 0 ?
              <div className="quantity"><button aria-label={`Remove one ${item.name}`} onClick={() => change(item.sku, -1)}><Minus size={15} /></button><span>{basket[item.sku]}</span><button aria-label={`Add one ${item.name}`} onClick={() => change(item.sku, 1)}><Plus size={15} /></button></div>
              : <button className="add" aria-label={`Add ${item.name}`} onClick={() => change(item.sku, 1)}>Add <Plus size={16} /></button>}</div>
          </div>
        </article>)}</div> : <p className="empty">No groceries match your search.</p>}
      </section>
      <footer><Sprout size={17} /> KiranaPulse <a href="/workspace">Orders and shop workspace</a><span>{preview ? "Catalogue preview" : store}</span></footer>
    </main>
    <dialog ref={dialog} className="panel">
      <div className="panel-heading"><h2>Your basket</h2><button className="icon" aria-label="Close basket" onClick={() => dialog.current?.close()}><X /></button></div>
      {selection.length ? <>
        <ul className="basket-list">{selection.map((item) => <li key={item.sku}><div><b>{item.name}</b><small>{basket[item.sku]} × {rupees(item.price)}{item.availability === "relay" ? " · Partner confirmation needed" : ""}</small></div><button className="icon" aria-label={`Remove one ${item.name}`} onClick={() => change(item.sku, -1)}><Minus size={17} /></button></li>)}</ul>
        <fieldset><legend>Fulfillment preference</legend><label><input type="radio" checked={method === "pickup"} onChange={() => setMethod("pickup")} /> Pickup at {store}</label><label><input type="radio" checked={method === "delivery"} onChange={() => setMethod("delivery")} /> Shop delivery, subject to availability</label></fieldset>
        <div className="total"><b>Estimated total</b><strong>{rupees(total)}</strong></div>
        {preview ? <p className="notice">Connect the store catalogue to place an order.</p> :
          <p><button className="primary" disabled={placing} onClick={placeOrder}>{placing ? "Placing order…" : "Place order"}</button></p>}
        {checkoutError && <p role="alert">{checkoutError} <a href="/workspace">Open sign-in</a></p>}
      </> : <p className="empty">Your basket is empty.</p>}
      <button className="primary" onClick={() => dialog.current?.close()}>Continue shopping <ArrowRight size={17} /></button>
    </dialog>
    <dialog ref={help} className="panel"><div className="panel-heading"><h2>{store}</h2><button className="icon" aria-label="Close shop information" onClick={() => help.current?.close()}><X /></button></div><p>When a product is out of stock here, the shop can ask a nearby partner to confirm the exact pack. Your order stays with {store}, whether you choose shop pickup or delivery.</p></dialog>
  </>;
}
