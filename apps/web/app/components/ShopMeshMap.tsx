"use client";

import { useMemo } from "react";
import L from "leaflet";
import { Circle, MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import "../map.css";

export type MapPinStore = {
  id?: number | string;
  slug: string;
  name: string;
  distance_m: number;
  lat: number;
  lng: number;
  area_label?: string | null;
  has_stock?: boolean;
  preferred?: boolean;
};

interface ShopMeshMapProps {
  mode: "customer" | "seller";
  center: { lat: number; lng: number; label: string };
  radiusM: number;
  stores: MapPinStore[];
  onSelectStore?: (store: MapPinStore) => void;
  onTogglePreferred?: (store: MapPinStore) => void;
}

function makePin(color: string, star = false): L.DivIcon {
  const starSvg = star
    ? `<circle cx="22" cy="7" r="6" fill="#f59e0b" stroke="#fff" stroke-width="1.5"/>`
    : "";
  return L.divIcon({
    className: "kp-pin-wrapper",
    iconSize: [30, 38],
    iconAnchor: [15, 38],
    popupAnchor: [0, -34],
    html: `<svg width="30" height="38" viewBox="0 0 28 36" fill="none" xmlns="http://www.w3.org/2000/svg">
      <path d="M14 2C7.925 2 3 6.925 3 13c0 8.25 11 21 11 21s11-12.75 11-21c0-6.075-4.925-11-11-11Z"
            fill="${color}" stroke="#ffffff" stroke-width="2"/>
      <circle cx="14" cy="13" r="4.5" fill="#ffffff"/>
      ${starSvg}
    </svg>`,
  });
}

export default function ShopMeshMap({
  mode,
  center,
  radiusM,
  stores,
  onSelectStore,
  onTogglePreferred,
}: ShopMeshMapProps) {
  const tileUrl = process.env.NEXT_PUBLIC_MAP_TILE_URL || "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
  const attribution = tileUrl.includes("cartocdn")
    ? "&copy; OpenStreetMap contributors &copy; CARTO"
    : "&copy; OpenStreetMap contributors";

  const originIcon = useMemo(() => makePin("#4f46e5"), []);
  const preferredIcon = useMemo(() => makePin("#059669", true), []);
  const availableIcon = useMemo(() => makePin("#0d9488"), []);
  const outIcon = useMemo(() => makePin("#94a3b8"), []);

  return (
    <div style={{ isolation: "isolate", zIndex: 1 }}>
      <MapContainer
        center={[center.lat, center.lng]}
        zoom={radiusM >= 5000 ? 12 : radiusM >= 2000 ? 14 : 15}
        scrollWheelZoom={true}
        className="kp-leaflet-map"
      >
        <TileLayer attribution={attribution} url={tileUrl} referrerPolicy="strict-origin-when-cross-origin" />
        <Circle
          center={[center.lat, center.lng]}
          radius={radiusM}
          pathOptions={{ color: "#4f46e5", fillColor: "#4f46e5", fillOpacity: 0.06, weight: 1.5, dashArray: "6 6" }}
        />
        <Marker position={[center.lat, center.lng]} icon={originIcon}>
          <Popup><strong>{center.label}</strong></Popup>
        </Marker>
        {stores.map((s) => {
          const icon = mode === "seller"
            ? (s.has_stock === false ? outIcon : s.preferred ? preferredIcon : availableIcon)
            : availableIcon;
          return (
            <Marker key={s.slug} position={[s.lat, s.lng]} icon={icon}>
              <Popup>
                <div style={{ display: "grid", gap: "4px", minWidth: "150px" }}>
                  <strong>{s.name}</strong>
                  <small>{s.distance_m} m away{s.area_label ? ` · ${s.area_label}` : ""}</small>
                  {mode === "seller" && (
                    <small style={{ fontWeight: 600, color: s.has_stock ? "#059669" : "#64748b" }}>
                      {s.has_stock ? "In stock" : "Out of stock"}
                    </small>
                  )}
                  {mode === "seller" && onTogglePreferred && (
                    <button
                      type="button"
                      className="ops-secondary"
                      style={{ padding: "4px 8px", fontSize: "12px" }}
                      onClick={() => onTogglePreferred(s)}
                    >
                      {s.preferred ? "★ Preferred" : "☆ Prefer"}
                    </button>
                  )}
                  {onSelectStore && (
                    <button
                      type="button"
                      className="primary"
                      disabled={mode === "seller" && s.has_stock === false}
                      style={{ padding: "5px 8px", fontSize: "12px" }}
                      onClick={() => onSelectStore(s)}
                    >
                      {mode === "customer" ? "Shop here" : "Request stock here"}
                    </button>
                  )}
                </div>
              </Popup>
            </Marker>
          );
        })}
      </MapContainer>
    </div>
  );
}
