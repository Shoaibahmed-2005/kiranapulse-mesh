import Workspace from "../workspace/workspace-client";

export default async function Seller({ searchParams }: { searchParams: Promise<{ signin?: string }> }) {
  return <Workspace view="seller" signInFailed={(await searchParams).signin === "failed"} />;
}
