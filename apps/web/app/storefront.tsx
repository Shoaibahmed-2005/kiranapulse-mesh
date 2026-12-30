"use client";

import { ArrowRight, Boxes, Carrot, ChevronDown, CircleHelp, ClipboardList, MapPin, Milk, Minus, Plus, Search, ShoppingBag, Sprout, Wheat, X } from "lucide-react";
import { useRef, useState } from "react";
import { Wordmark } from "./wordmark";
import { api, type Order } from "./mesh-client";
import ShopMeshMapClient from "./components/ShopMeshMapClient";
import type { MapPinStore } from "./components/ShopMeshMap";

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

type NearbyStore = MapPinStore;

export function Storefront({ store, storeSlug, products, preview }: {
  store: string; storeSlug: string; products: Product[]; preview: boolean;
}) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [basket, setBasket] = useState<Record<string, number>>({});
  const [method, setMethod] = useState<"pickup" | "delivery">("pickup");
  const [placing, setPlacing] = useState(false);
  const [checkoutError, setCheckoutError] = useState("");
  const [stores, setStores] = useState<NearbyStore[]>([]);
  const [discoveryMessage, setDiscoveryMessage] = useState("");
  const [finderMode, setFinderMode] = useState<"list" | "map">("list");
  const [radiusM, setRadiusM] = useState(5000);
  const [searchCenter, setSearchCenter] = useState({ lat: 13.0588, lng: 80.2756, label: "Triplicane, Chennai" });
  const request = useRef<{ basket: string; id: string } | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const help = useRef<HTMLDialogElement>(null);
  const location = useRef<HTMLDialogElement>(null);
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

  async function findStores(lat: number, lng: number, nextRadius = radiusM, label = "Selected location") {
    setStores([]);
    setSearchCenter({ lat, lng, label });
    setDiscoveryMessage("Finding stores…");
    try {
      const result = await api<NearbyStore[]>(`/api/stores?lat=${lat}&lng=${lng}&radius_m=${nextRadius}`);
      setStores(result);
      setDiscoveryMessage(result.length ? "" : `No stores found within ${nextRadius / 1000} km.`);
    } catch {
      setDiscoveryMessage("Nearby stores are unavailable. Try again shortly.");
    }
  }

  function findByLocation() {
    if (!window.isSecureContext) {
      setDiscoveryMessage("Live location needs HTTPS on your phone. Use Browse Triplicane on this Wi-Fi preview.");
      return;
    }
    if (!navigator.geolocation) {
      setDiscoveryMessage("This browser does not support live location. Choose Browse Triplicane to continue.");
      return;
    }
    setDiscoveryMessage("Waiting for location permission…");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => { void findStores(coords.latitude, coords.longitude); },
      (error) => setDiscoveryMessage(error.code === 1
        ? "Location access is blocked. Allow location in your browser’s site settings, or choose Browse Triplicane."
        : error.code === 3
          ? "Getting your location took too long. Try again or choose Browse Triplicane."
          : "Your device couldn’t determine its location. Check that location services are on, or choose Browse Triplicane."),
      { timeout: 12000, maximumAge: 60000 },
    );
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
        items, fulfillment: method, request_id: request.current.id, store_slug: storeSlug,
      });
      window.location.assign("/orders");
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
        <button className="location" type="button" onClick={() => location.current?.showModal()}><MapPin size={19} /><span><strong>{store}</strong><small>Triplicane, Chennai</small></span><ChevronDown size={15} /></button>
        <form className="search" role="search" onSubmit={(event) => { event.preventDefault(); document.getElementById("shelves")?.scrollIntoView(); }}>
          <Search size={20} /><input aria-label="Search groceries" placeholder="Search atta, rice, milk…" value={query} onChange={(event) => setQuery(event.target.value)} />
        </form>
        <a className="shop-order-link" href="/orders"><ClipboardList size={18} /><span>My orders</span></a>
        <button className="bag" onClick={() => dialog.current?.showModal()}><ShoppingBag size={18} /> <span>Basket</span> <b>{quantity}</b></button>
      </div>
    </header>
    <main className="wrap">
      <section className="shelves" id="shelves">
        <div className="shelf-heading"><h1>Groceries at {store}</h1><button className="text-button" onClick={() => help.current?.showModal()}><CircleHelp size={17} /> How partner stock works</button></div>
        <div className="filters" aria-label="Product categories">{filters.map(({ name, icon: Icon }) => <button key={name} aria-pressed={category === name} onClick={() => setCategory(name)}><Icon size={18} /> {name}</button>)}</div>
        {visible.length ? <div className="products">{visible.map((item) => <article className="product" key={item.sku}>
          <div className="product-image">{item.image ? <img src={item.image} alt="" /> : <ShoppingBag size={48} />}
            {item.availability === "relay" && <span className="relay">Out here · partner stock check</span>}
          </div>
          <div className="product-info"><span className="size">{item.size ?? item.category}</span><h3>{item.name}</h3>
            <div className="product-bottom"><strong>{rupees(item.price)}</strong>{basket[item.sku] > 0 ?
              <div className="quantity"><button aria-label={`Remove one ${item.name}`} onClick={() => change(item.sku, -1)}><Minus size={15} /></button><span>{basket[item.sku]}</span><button aria-label={`Add one ${item.name}`} onClick={() => change(item.sku, 1)}><Plus size={15} /></button></div>
              : <button className="add" aria-label={`Add ${item.name}`} onClick={() => change(item.sku, 1)}>Add <Plus size={16} /></button>}</div>
          </div>
        </article>)}</div> : <p className="empty">{preview && storeSlug !== "senthil-stores" ?
          "This catalogue is unavailable. Choose another shop or try again." : "No groceries match your search."}</p>}
      </section>
      <footer><Sprout size={17} /> KiranaPulse <nav className="workspace-links" aria-label="Shopping"><a href="/orders">My orders</a></nav>{preview && <span>Catalogue preview</span>}</footer>
    </main>
    {quantity > 0 && <aside className="mobile-basket" aria-label="Basket summary">
      <div><strong>{rupees(total)}</strong><small>{quantity} {quantity === 1 ? "item" : "items"}</small></div>
      <button onClick={() => dialog.current?.showModal()}>View basket <ArrowRight size={17} /></button>
    </aside>}
    <dialog ref={dialog} className="panel">
      <div className="panel-heading"><h2>Your basket</h2><button className="icon" aria-label="Close basket" onClick={() => dialog.current?.close()}><X /></button></div>
      {selection.length ? <>
        <ul className="basket-list">{selection.map((item) => <li key={item.sku}><div className="order-item">
          {item.image && <span className="order-item-photo"><img src={item.image} alt="" /></span>}
          <div><b>{item.name}</b><small>{item.availability === "relay" ? "Partner confirmation needed · " : ""}{rupees(item.price)} each</small></div></div>
          <div className="quantity"><button aria-label={`Remove one ${item.name}`} onClick={() => change(item.sku, -1)}><Minus size={15} /></button><span>{basket[item.sku]}</span><button aria-label={`Add one ${item.name}`} onClick={() => change(item.sku, 1)}><Plus size={15} /></button></div></li>)}</ul>
        <fieldset><legend>Fulfillment preference</legend><label><input type="radio" checked={method === "pickup"} onChange={() => setMethod("pickup")} /> Pickup at {store}</label><label><input type="radio" checked={method === "delivery"} onChange={() => setMethod("delivery")} /> Shop delivery, subject to availability</label></fieldset>
        <div className="total"><b>Estimated total</b><strong>{rupees(total)}</strong></div>
        {preview ? <p className="notice">Connect the store catalogue to place an order.</p> :
          <p><button className="primary" disabled={placing} onClick={placeOrder}>{placing ? "Placing order…" : "Place order"}</button></p>}
        {checkoutError && <p role="alert">{checkoutError} <a href="/orders">Open sign-in</a></p>}
      </> : <p className="empty">Your basket is empty.</p>}
      <button className="primary" onClick={() => dialog.current?.close()}>Continue shopping <ArrowRight size={17} /></button>
    </dialog>
    <dialog ref={help} className="panel"><div className="panel-heading"><h2>{store}</h2><button className="icon" aria-label="Close shop information" onClick={() => help.current?.close()}><X /></button></div><p>When a product is out of stock here, the shop can ask a nearby partner to confirm the exact pack. Your order stays with {store}, whether you choose shop pickup or delivery.</p></dialog>
    <dialog ref={location} className="panel" style={{ maxWidth: "720px", width: "92vw" }}>
      <div className="panel-heading"><h2>Find a nearby kirana</h2>
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <div className="kp-radius-chips" role="group" aria-label="View mode">
            <button type="button" className="kp-radius-chip" aria-pressed={finderMode === "list"} onClick={() => setFinderMode("list")}>List</button>
            <button type="button" className="kp-radius-chip" aria-pressed={finderMode === "map"} onClick={() => setFinderMode("map")}>Map</button>
          </div>
          <button className="icon" aria-label="Close shop finder" onClick={() => location.current?.close()}><X /></button>
        </div>
      </div>
      <div className="kp-radius-bar">
        <div className="workspace-actions" style={{ margin: 0 }}>
          <button className="primary" onClick={findByLocation}>Use my location</button>
          <button className="add" onClick={() => void findStores(13.0588, 80.2756, radiusM, "Triplicane, Chennai")}>Browse Triplicane</button>
        </div>
        <div className="kp-radius-chips" role="group" aria-label="Search radius">
          {[1000, 3000, 5000, 10000].map((r) => (
            <button key={r} type="button" className="kp-radius-chip" aria-pressed={radiusM === r}
              onClick={() => { setRadiusM(r); if (stores.length) void findStores(searchCenter.lat, searchCenter.lng, r, searchCenter.label); }}>
              {r / 1000} km
            </button>
          ))}
        </div>
      </div>
      {discoveryMessage && <p role="status">{discoveryMessage}</p>}
      {finderMode === "map" ? (
        <ShopMeshMapClient
          mode="customer"
          center={searchCenter}
          radiusM={radiusM}
          stores={stores}
          onSelectStore={(shop) => { window.location.assign(`/?store=${encodeURIComponent(shop.slug)}`); }}
        />
      ) : (
        <ul className="basket-list">{stores.map((shop) => <li key={shop.slug}>
          <a href={`/?store=${encodeURIComponent(shop.slug)}`}>{shop.name}</a><small>{shop.distance_m} m away</small>
        </li>)}</ul>
      )}
    </dialog>
  </>;
}
