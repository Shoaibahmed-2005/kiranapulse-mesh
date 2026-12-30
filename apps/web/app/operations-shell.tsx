import { Activity, Boxes, ClipboardList, Download, LayoutDashboard, LogOut, Network, ShoppingBag, Store, Users } from "lucide-react";
import type { ReactNode } from "react";
import { Wordmark } from "./wordmark";

export function OperationsShell({ path, title, description, signedIn, showAdminNavigation, children }: {
  path: string; title: string; description: string; signedIn: boolean; showAdminNavigation?: boolean; children: ReactNode;
}) {
  const admin = path === "/admin";
  const customer = path === "/orders";
  const label = customer ? "My orders" : path === "/seller" ? "Selling shop" : path === "/partner" ? "Partner offers" : "Platform admin";
  const PortalIcon = customer ? ClipboardList : path === "/seller" ? Store : Network;
  return <div className={admin ? "ops-shell" : customer ? "portal-shell portal-customer" : "portal-shell portal-merchant"}>
    {admin && <aside className="ops-sidebar">
      <a className="ops-brand" href="/admin" aria-label="KiranaPulse admin"><Wordmark /></a>
      {showAdminNavigation && <nav aria-label="Admin sections">
        <a href="/admin" aria-current="page"><LayoutDashboard size={18} /> Overview</a>
        <a href="#order-activity"><Activity size={18} /> Activity</a>
        <a href="#recent-orders"><ClipboardList size={18} /> Orders</a>
        <a href="#customers"><Users size={18} /> Customers</a>
        <a href="#memberships"><Store size={18} /> Sellers &amp; partners</a>
        <a href="#exports"><Download size={18} /> Exports</a>
      </nav>}
    </aside>}
    <main className="ops-main">
      <div className="ops-topbar">
        <div>{admin ? <Boxes size={17} /> :
          <a href={customer ? "/" : path} className="portal-brand" aria-label="KiranaPulse"><Wordmark /></a>}
          <span className="portal-name">{!admin && <PortalIcon size={16} />}{label}</span></div>
        <div className="portal-actions">
          {customer && <a className="ops-secondary" href="/"><ShoppingBag size={16} /> Browse groceries</a>}
          {signedIn && <form method="post" action="/api/session/logout"><input type="hidden" name="returnTo" value={path} /><button className="ops-secondary"><LogOut size={16} /> Sign out</button></form>}
        </div>
      </div>
      <div className="ops-body">
        <header className="ops-heading"><h1>{title}</h1><p>{description}</p></header>
        {children}
      </div>
    </main>
  </div>;
}
