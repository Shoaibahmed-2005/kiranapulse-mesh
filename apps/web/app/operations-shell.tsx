import { ArrowUpRight, Boxes, ClipboardList, LayoutDashboard, LogOut, Network, ShoppingBag, Store } from "lucide-react";
import type { ReactNode } from "react";
import { Wordmark } from "./wordmark";

const navigation = [
  { href: "/", label: "Storefront", icon: ShoppingBag },
  { href: "/orders", label: "My orders", icon: ClipboardList },
  { href: "/seller", label: "Selling shop", icon: Store },
  { href: "/partner", label: "Partner offers", icon: Network },
  { href: "/admin", label: "Platform admin", icon: LayoutDashboard },
];

export function OperationsShell({ path, title, description, signedIn, children }: {
  path: string;
  title: string;
  description: string;
  signedIn: boolean;
  children: ReactNode;
}) {
  const current = navigation.find((item) => item.href === path);
  return <div className="ops-shell">
    <aside className="ops-sidebar">
      <a className="ops-brand" href="/" aria-label="KiranaPulse storefront"><Wordmark /></a>
      <nav aria-label="KiranaPulse portals">
        {navigation.map(({ href, label, icon: Icon }) => <a key={href} href={href}
          aria-current={href === path ? "page" : undefined}>
          <Icon size={18} /><span>{label}</span>{href === "/" && <ArrowUpRight className="ops-external" size={14} />}
        </a>)}
      </nav>
    </aside>
    <main className="ops-main">
      <div className="ops-topbar"><div><Boxes size={17} /> <span>KiranaPulse</span> <span aria-hidden="true">/</span> <strong>{current?.label}</strong></div>
        {signedIn && <form method="post" action="/api/session/logout"><input type="hidden" name="returnTo" value={path} /><button className="ops-secondary"><LogOut size={16} /> Sign out</button></form>}
      </div>
      <div className="ops-body">
        <header className="ops-heading"><h1>{title}</h1><p>{description}</p></header>
        {children}
      </div>
    </main>
  </div>;
}
