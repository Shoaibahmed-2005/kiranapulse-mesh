"use client";

import dynamic from "next/dynamic";

const ShopLocationPickerClient = dynamic(() => import("./ShopLocationPicker"), {
  ssr: false,
  loading: () => <p className="ops-hint">Loading interactive street map…</p>,
});

export default ShopLocationPickerClient;
