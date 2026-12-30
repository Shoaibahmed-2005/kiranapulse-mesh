import type { Metadata } from "next";
import Workspace from "../workspace/workspace-client";

export const metadata: Metadata = {
  title: "KiranaPulse | My orders",
};

export default async function Orders({ searchParams }: { searchParams: Promise<{ signin?: string }> }) {
  return <Workspace view="customer" signInResult={(await searchParams).signin} />;
}
