import Workspace from "../workspace/workspace-client";

export default async function Orders({ searchParams }: { searchParams: Promise<{ signin?: string }> }) {
  return <Workspace view="customer" signInFailed={(await searchParams).signin === "failed"} />;
}
