import type { Metadata } from "next";
import Workspace from "../workspace/workspace-client";

export const metadata: Metadata = {
  title: "KiranaPulse | Selling shop",
};

export default async function Seller({ searchParams }: { searchParams: Promise<{ signin?: string }> }) {
  return <Workspace view="seller" signInResult={(await searchParams).signin} />;
}
