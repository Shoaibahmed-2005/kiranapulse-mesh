"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

const STEPS = [
  { href: "/", label: "1. Order Stockout (/)" },
  { href: "/seller", label: "2. Trigger Mesh (/seller)" },
  { href: "/partner", label: "3. Verify & Accept (/partner)" },
  { href: "/orders", label: "4. Pay Test Mode (/orders)" },
  { href: "/admin", label: "5. Fulfill & Audit (/admin)" },
] as const;

export function DemoTourBanner() {
  const pathname = usePathname();
  const [hidden, setHidden] = useState(false);

  useEffect(() => {
    try {
      const saved = window.sessionStorage.getItem("kp_demo_tour_hidden");
      if (saved === "1" || saved === "0") {
        setHidden(saved === "1");
      } else if (window.matchMedia("(max-width: 768px)").matches) {
        setHidden(true);
      }
    } catch {
      // Ignore storage access errors in restricted browsers.
    }
  }, []);

  if (process.env.NEXT_PUBLIC_DEMO_MODE !== "true") {
    return null;
  }

  function toggle() {
    const next = !hidden;
    setHidden(next);
    try {
      window.sessionStorage.setItem("kp_demo_tour_hidden", next ? "1" : "0");
    } catch {
      // Ignore storage access errors.
    }
  }

  return (
    <aside className="demo-tour" aria-label="Try the Mesh guided tour">
      <div className="demo-tour-inner">
        <span className="demo-tour-title">Try the Mesh</span>
        {!hidden ? (
          <div className="demo-tour-steps">
            {STEPS.map((step) => (
              <Link
                key={step.href}
                href={step.href}
                className="demo-tour-step"
                aria-current={pathname === step.href ? "page" : undefined}
              >
                {step.label}
              </Link>
            ))}
          </div>
        ) : null}
        <button type="button" className="demo-tour-toggle" onClick={toggle}>
          {hidden ? "Show guide" : "Hide"}
        </button>
      </div>
    </aside>
  );
}
