"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import {
  Circle,
  MapContainer,
  Marker,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";
import "leaflet/dist/leaflet.css";
import "../map.css";

export interface NeighborPreviewPin {
  id: string;
  name: string;
  lat: number;
  lng: number;
}

export interface ShopLocationValue {
  lat: number;
  lng: number;
  address_line: string;
  area_label: string;
  pincode: string;
  relay_radius_m: number;
}

interface ShopLocationPickerProps {
  initial: ShopLocationValue;
  storeName: string;
  nearbyStores?: NeighborPreviewPin[];
  onSave: (value: ShopLocationValue) => Promise<void>;
}

function ClickAndRecenter({
  onPick,
}: {
  onPick: (lat: number, lng: number) => void;
}) {
  const map = useMap();
  useMapEvents({
    click(e) {
      onPick(e.latlng.lat, e.latlng.lng);
      map.panTo(e.latlng, { animate: true });
    },
  });
  return null;
}

function FlyToPoint({ lat, lng }: { lat: number; lng: number }) {
  const map = useMap();
  const prev = useRef(`${lat.toFixed(5)},${lng.toFixed(5)}`);
  useEffect(() => {
    const next = `${lat.toFixed(5)},${lng.toFixed(5)}`;
    if (prev.current !== next) {
      prev.current = next;
      map.flyTo([lat, lng], Math.max(map.getZoom(), 16), { duration: 0.5 });
    }
  }, [map, lat, lng]);
  return null;
}

function makeSvgPin(color: string): L.DivIcon {
  return L.divIcon({
    className: "kp-pin-wrapper",
    iconSize: [30, 38],
    iconAnchor: [15, 38],
    popupAnchor: [0, -34],
    html: `
      <svg width="30" height="38" viewBox="0 0 28 36" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M14 2C7.925 2 3 6.925 3 13c0 8.25 11 21 11 21s11-12.75 11-21c0-6.075-4.925-11-11-11Z"
              fill="${color}" stroke="#ffffff" stroke-width="2"/>
        <circle cx="14" cy="13" r="4.5" fill="#ffffff"/>
      </svg>
    `,
  });
}

export default function ShopLocationPicker({
  initial,
  storeName,
  nearbyStores = [],
  onSave,
}: ShopLocationPickerProps) {
  const [lat, setLat] = useState(initial.lat);
  const [lng, setLng] = useState(initial.lng);
  const [addressLine, setAddressLine] = useState(initial.address_line);
  const [areaLabel, setAreaLabel] = useState(initial.area_label);
  const [pincode, setPincode] = useState(initial.pincode);
  const [relayRadiusM, setRelayRadiusM] = useState(initial.relay_radius_m);

  const [searchText, setSearchText] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const myPin = useMemo(() => makeSvgPin("#1d4d3a"), []);
  const neighborPin = useMemo(() => makeSvgPin("#0d9488"), []);

  async function reverseGeocode(newLat: number, newLng: number) {
    try {
      const res = await fetch(
        `/api/mesh/geo/reverse?lat=${newLat.toFixed(6)}&lng=${newLng.toFixed(6)}`,
      );
      if (!res.ok) return;
      const data = await res.json();
      if (data.address_line) setAddressLine(data.address_line);
      if (data.area_label) setAreaLabel(data.area_label);
      if (data.pincode) setPincode(data.pincode);
    } catch {
      // Non-blocking: seller can always edit address fields manually.
    }
  }

  function handlePinMoved(newLat: number, newLng: number) {
    setLat(Number(newLat.toFixed(6)));
    setLng(Number(newLng.toFixed(6)));
    setStatusMsg("Pin moved — click Save Shop Location to apply.");
    void reverseGeocode(newLat, newLng);
  }

  function handleUseGps() {
    if (!navigator.geolocation) {
      setStatusMsg("GPS is not available in this browser.");
      return;
    }
    setStatusMsg("Detecting current GPS location...");
    navigator.geolocation.getCurrentPosition(
      (pos) => handlePinMoved(pos.coords.latitude, pos.coords.longitude),
      () => setStatusMsg("Could not read GPS permission. Click the map to drop your pin."),
    );
  }

  async function handleSearchArea() {
    if (!searchText.trim()) return;
    setStatusMsg("Searching area...");
    try {
      const res = await fetch(
        `/api/mesh/geo/search?q=${encodeURIComponent(searchText.trim())}`,
      );
      if (!res.ok) throw new Error("Area not found");
      const hit = await res.json();
      handlePinMoved(hit.lat, hit.lng);
      setStatusMsg(`Centered on ${hit.area_label || searchText}. Drag pin to exact shopfront.`);
    } catch {
      setStatusMsg("Location not found. Try a nearby road name or click the map directly.");
    }
  }

  async function handleSave() {
    setSaving(true);
    setStatusMsg(null);
    try {
      await onSave({
        lat,
        lng,
        address_line: addressLine,
        area_label: areaLabel,
        pincode,
        relay_radius_m: relayRadiusM,
      });
      setStatusMsg("Shop location saved. Customer and neighbor distances updated.");
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed to save location");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="kp-picker-shell">
      <form
        className="kp-picker-toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          void handleSearchArea();
        }}
      >
        <input
          type="text"
          aria-label="Search street or locality"
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          placeholder="Search street or locality (e.g., Triplicane High Road, Chennai)"
        />
        <button type="submit">Find</button>
        <button type="button" onClick={handleUseGps}>
          Use My GPS
        </button>
      </form>

      <MapContainer
        center={[lat, lng]}
        zoom={16}
        scrollWheelZoom={true}
        className="kp-leaflet-map"
      >
        <TileLayer
          attribution={
            process.env.NEXT_PUBLIC_MAP_TILE_URL?.includes("cartocdn")
              ? "&copy; OpenStreetMap contributors &copy; CARTO"
              : "&copy; OpenStreetMap contributors"
          }
          url={process.env.NEXT_PUBLIC_MAP_TILE_URL || "https://tile.openstreetmap.org/{z}/{x}/{y}.png"}
          referrerPolicy="strict-origin-when-cross-origin"
        />

        <ClickAndRecenter onPick={handlePinMoved} />
        <FlyToPoint lat={lat} lng={lng} />

        <Circle
          center={[lat, lng]}
          radius={relayRadiusM}
          pathOptions={{
            color: "#1d4d3a",
            fillColor: "#1d4d3a",
            fillOpacity: 0.08,
            weight: 1.5,
            dashArray: "6 6",
          }}
        />

        <Marker
          position={[lat, lng]}
          icon={myPin}
          draggable={true}
          eventHandlers={{
            dragend(e) {
              const p = e.target.getLatLng();
              handlePinMoved(p.lat, p.lng);
            },
          }}
        >
          <Popup>
            <strong>{storeName}</strong>
            <div>Drag pin or click map to reposition</div>
          </Popup>
        </Marker>

        {nearbyStores.map((n) => (
          <Marker key={n.id} position={[n.lat, n.lng]} icon={neighborPin}>
            <Popup>
              <strong>{n.name}</strong> (Partner in mesh)
            </Popup>
          </Marker>
        ))}
      </MapContainer>
      <div className="kp-map-legend">
        <span><i style={{ background: "#1d4d3a" }} /> Your shop (draggable)</span>
        <span><i style={{ background: "#0d9488" }} /> Partner shop in mesh</span>
        <span>Dashed ring = relay radius</span>
      </div>

      <div className="kp-picker-fields">
        <div className="kp-coords-readout">
          <span>
            Lat: <code>{lat.toFixed(6)}</code>
          </span>
          <span>
            Lng: <code>{lng.toFixed(6)}</code>
          </span>
          <label>
            Relay radius: <strong>{(relayRadiusM / 1000).toFixed(1)} km</strong>
            <input
              type="range"
              min={500}
              max={3000}
              step={250}
              value={relayRadiusM}
              onChange={(e) => setRelayRadiusM(Number(e.target.value))}
            />
          </label>
        </div>

        <input
          type="text"
          value={addressLine}
          onChange={(e) => setAddressLine(e.target.value)}
          placeholder="Shop street address / landmark"
        />
        <div className="kp-picker-row">
          <input
            type="text"
            value={areaLabel}
            onChange={(e) => setAreaLabel(e.target.value)}
            placeholder="Area (e.g., Triplicane)"
          />
          <input
            type="text"
            value={pincode}
            onChange={(e) => setPincode(e.target.value)}
            placeholder="PIN code (e.g., 600005)"
          />
        </div>

        <button className="primary" type="button" disabled={saving} onClick={() => void handleSave()}>
          {saving ? "Saving..." : "Save Shop Location"}
        </button>
        {statusMsg ? (
          <p className="kp-picker-status" role="status">
            {statusMsg}
          </p>
        ) : null}
      </div>
    </div>
  );
}
