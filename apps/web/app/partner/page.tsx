import type { Metadata } from "next";
import Workspace from "../workspace/workspace-client";

export const metadata: Metadata = {
  title: "KiranaPulse | Partner offers",
};

export default async function Partner({ searchParams }: { searchParams: Promise<{ signin?: string }> }) {
  return <Workspace view="partner" signInResult={(await searchParams).signin} />;
}
