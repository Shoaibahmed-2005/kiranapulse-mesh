import Workspace from "../workspace/workspace-client";

export default async function Partner({ searchParams }: { searchParams: Promise<{ signin?: string }> }) {
  return <Workspace view="partner" signInFailed={(await searchParams).signin === "failed"} />;
}
