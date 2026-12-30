import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./store.css";
import "./demo.css";
import { DemoControlBar } from "./components/DemoControlBar";
import { DemoTourBanner } from "./components/DemoTourBanner";

export const metadata: Metadata = {
  title: "KiranaPulse | Senthil Stores",
  description: "Shop your neighbourhood groceries from Senthil Stores, Triplicane.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <DemoTourBanner />
        {children}
        <DemoControlBar />
      </body>
    </html>
  );
}
