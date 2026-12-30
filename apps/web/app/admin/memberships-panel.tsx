"use client";

import { FormEvent, useEffect, useState } from "react";

type StoreOption = { slug: string; name: string };
type Membership = {
  user_id: string;
  email: string | null;
  store_slug: string;
  store_name: string;
  portal_role: "seller" | "partner";
};

export function MembershipsPanel() {
  const [stores, setStores] = useState<StoreOption[]>([]);
  const [memberships, setMemberships] = useState<Membership[]>([]);
  const [email, setEmail] = useState("");
  const [storeSlug, setStoreSlug] = useState("senthil-stores");
  const [portalRole, setPortalRole] = useState<"seller" | "partner">("seller");
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const res = await fetch("/api/mesh/admin/memberships", { cache: "no-store" });
    if (!res.ok) return;
    const data = await res.json();
    setStores(data.stores ?? []);
    setMemberships(data.memberships ?? []);
    if (data.stores?.length && !data.stores.some((s: StoreOption) => s.slug === storeSlug)) {
      setStoreSlug(data.stores[0].slug);
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function onGrant(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const res = await fetch("/api/mesh/admin/memberships", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, store_slug: storeSlug, portal_role: portalRole }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice(typeof body?.detail === "string" ? body.detail : "Could not grant role.");
        return;
      }
      setEmail("");
      setNotice(`Granted ${body.portal_role} access for ${body.store_name}.`);
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  async function onRevoke(member: Membership) {
    setBusy(true);
    setNotice(null);
    try {
      const res = await fetch("/api/mesh/admin/memberships/revoke", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: member.user_id, store_slug: member.store_slug }),
      });
      if (!res.ok) {
        setNotice("Could not revoke access.");
        return;
      }
      setNotice(`Revoked ${member.portal_role} access for ${member.store_name}.`);
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="workspace-card" id="memberships">
      <h2>Manage sellers &amp; partners</h2>
      <p className="ops-hint">
        Grant seller or partner access to an existing registered user email.
      </p>
      <form onSubmit={onGrant} style={{ display: "flex", flexWrap: "wrap", gap: "8px", marginBottom: "14px" }}>
        <input
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="user@example.com"
          aria-label="User email"
          style={{ flex: "1 1 200px", padding: "8px 10px", borderRadius: "6px", border: "1px solid #c9c4b8" }}
        />
        <select
          value={storeSlug}
          onChange={(e) => setStoreSlug(e.target.value)}
          aria-label="Store"
          style={{ padding: "8px 10px", borderRadius: "6px", border: "1px solid #c9c4b8" }}
        >
          {stores.map((s) => (
            <option key={s.slug} value={s.slug}>
              {s.name}
            </option>
          ))}
        </select>
        <select
          value={portalRole}
          onChange={(e) => setPortalRole(e.target.value as "seller" | "partner")}
          aria-label="Role"
          style={{ padding: "8px 10px", borderRadius: "6px", border: "1px solid #c9c4b8" }}
        >
          <option value="seller">Seller</option>
          <option value="partner">Partner</option>
        </select>
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Saving…" : "Grant access"}
        </button>
      </form>
      {notice ? <p className="ops-hint" role="status">{notice}</p> : null}
      {memberships.length ? (
        <div className="ops-table-scroll">
          <table className="ops-table">
            <thead>
              <tr>
                <th>Account</th>
                <th>Store</th>
                <th>Role</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {memberships.map((m) => (
                <tr key={`${m.user_id}-${m.store_slug}`}>
                  <td>{m.email ?? m.user_id}</td>
                  <td>{m.store_name}</td>
                  <td><span className="ops-badge">{m.portal_role}</span></td>
                  <td>
                    <button
                      type="button"
                      className="ops-secondary"
                      disabled={busy}
                      onClick={() => void onRevoke(m)}
                    >
                      Revoke
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="ops-hint">No seller or partner memberships yet.</p>
      )}
    </section>
  );
}
