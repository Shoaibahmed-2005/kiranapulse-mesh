"use client";

import { MapPin } from "lucide-react";
import { useEffect, useState } from "react";
import ShopLocationPickerClient from "./ShopLocationPickerClient";
import type { NeighborPreviewPin, ShopLocationValue } from "./ShopLocationPicker";

type StoreLocationPayload = ShopLocationValue & {
  id: string;
  slug: string;
  name: string;
  nearby_stores: NeighborPreviewPin[];
};

export function SellerLocationSettings() {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<StoreLocationPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || data) return;
    let active = true;
    async function load() {
      try {
        const res = await fetch("/api/mesh/merchant/store/location", { cache: "no-store" });
        const body = await res.json().catch(() => ({}));
        if (!res.ok) {
          if (active) setError(typeof body?.detail === "string" ? body.detail : "Could not load store location.");
          return;
        }
        if (active) setData(body);
      } catch {
        if (active) setError("Could not reach location service.");
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [open, data]);

  async function save(value: ShopLocationValue) {
    const res = await fetch("/api/mesh/merchant/store/location", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(value),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(typeof body?.detail === "string" ? body.detail : "Failed to save location");
    }
    setData((prev) => (prev ? { ...prev, ...body } : prev));
  }

  return (
    <section className="workspace-card" id="store-location">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "12px", flexWrap: "wrap" }}>
        <div>
          <h2 style={{ display: "flex", alignItems: "center", gap: "6px", margin: 0 }}>
            <MapPin size={18} /> Store Location &amp; Mesh Settings
          </h2>
          <p className="ops-hint" style={{ margin: "4px 0 0" }}>
            Drag your shop pin on the OpenStreetMap street map and adjust your relay coverage radius (500 m–3 km).
          </p>
        </div>
        <button type="button" className="ops-secondary" onClick={() => setOpen((v) => !v)}>
          {open ? "Close map" : "Open map picker"}
        </button>
      </div>
      {open ? (
        <div style={{ marginTop: "14px" }}>
          {error ? <p className="ops-notice" role="alert">{error}</p> : null}
          {!data && !error ? <p className="ops-hint">Loading store coordinates…</p> : null}
          {data ? (
            <ShopLocationPickerClient
              initial={{
                lat: data.lat,
                lng: data.lng,
                address_line: data.address_line,
                area_label: data.area_label,
                pincode: data.pincode,
                relay_radius_m: data.relay_radius_m,
              }}
              storeName={data.name}
              nearbyStores={data.nearby_stores}
              onSave={save}
            />
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
