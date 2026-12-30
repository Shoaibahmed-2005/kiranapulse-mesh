"use client";

import dynamic from "next/dynamic";

const ShopMeshMapClient = dynamic(() => import("./ShopMeshMap"), {
  ssr: false,
  loading: () => <p className="ops-hint">Loading street map…</p>,
});

export default ShopMeshMapClient;
