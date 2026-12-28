import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./store.css";

export const metadata: Metadata = {
  title: "KiranaPulse | Senthil Stores",
  description: "Shop your neighbourhood groceries from Senthil Stores, Triplicane.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
