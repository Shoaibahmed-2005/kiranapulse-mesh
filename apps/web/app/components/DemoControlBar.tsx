"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

type DemoRole = "customer" | "seller" | "partner" | "admin" | "all";

export function DemoControlBar() {
  const pathname = usePathname();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 3000);
    return () => clearTimeout(timer);
  }, [toast]);

  if (process.env.NEXT_PUBLIC_DEMO_MODE !== "true") {
    return null;
  }

  async function switchRole(role: DemoRole, targetPath: string) {
    setBusy(true);
    setToast(null);
    try {
      const res = await fetch("/api/session/demo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setToast(`Role switch failed (HTTP ${res.status}): ${body?.detail ?? "error"}`);
        return;
      }
      setToast(role === "all" ? "All 4 portals unlocked!" : `Switched to ${role}`);
      router.push(targetPath);
      router.refresh();
    } catch {
      setToast("Could not reach /api/session/demo");
    } finally {
      setBusy(false);
    }
  }

  async function resetSandbox() {
    if (!window.confirm("Reset demo orders, relays, payments, and restore all 15 SKUs?")) {
      return;
    }
    setBusy(true);
    setToast(null);
    try {
      const res = await fetch("/api/mesh/demo/reset", { method: "POST" });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setToast(`Reset failed (HTTP ${res.status}): ${body?.detail ?? "error"}`);
        return;
      }
      setToast(`Reset done (${body.restored_stores} stores, ${body.restored_skus} SKUs)`);
      router.refresh();
      if (pathname !== "/") {
        router.push("/");
      }
    } catch {
      setToast("Could not reach /api/mesh/demo/reset");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="demo-dock-spacer" aria-hidden="true" />
      <nav className="demo-dock" aria-label="Guest demo controls">
        <span className="demo-dock-label">Sandbox</span>
        <button
          type="button"
          disabled={busy}
          data-active={pathname === "/"}
          onClick={() => void switchRole("customer", "/")}
        >
          Customer (/)
        </button>
        <button
          type="button"
          disabled={busy}
          data-active={pathname === "/orders"}
          onClick={() => void switchRole("customer", "/orders")}
        >
          Orders
        </button>
        <button
          type="button"
          disabled={busy}
          data-active={pathname === "/seller"}
          onClick={() => void switchRole("seller", "/seller")}
        >
          Seller
        </button>
        <button
          type="button"
          disabled={busy}
          data-active={pathname === "/partner"}
          onClick={() => void switchRole("partner", "/partner")}
        >
          Partner
        </button>
        <button
          type="button"
          disabled={busy}
          data-active={pathname === "/admin"}
          onClick={() => void switchRole("admin", "/admin")}
        >
          Admin
        </button>
        <button
          type="button"
          className="demo-dock-accent"
          disabled={busy}
          onClick={() => void switchRole("all", pathname || "/orders")}
        >
          Unlock All 4
        </button>
        <button
          type="button"
          className="demo-dock-danger"
          disabled={busy}
          onClick={() => void resetSandbox()}
        >
          Reset
        </button>
        {toast ? (
          <div className="demo-dock-toast" role="status">
            {toast}
          </div>
        ) : null}
      </nav>
    </>
  );
}
