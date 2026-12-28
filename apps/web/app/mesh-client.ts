export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(typeof payload.detail === "string" ? payload.detail : "The request could not be completed");
  }
  return payload as T;
}

export type Order = {
  id: string;
  store_slug: string;
  status: "sourcing" | "confirmed" | "ready" | "completed" | "cancelled";
  fulfillment: "pickup" | "delivery";
  total_paise: number;
  payment_status: "unpaid" | "test_pending" | "test_paid";
  items: { sku: string; name: string; quantity: number; reserved: boolean }[];
};

export const orderStatus: Record<Order["status"], string> = {
  sourcing: "Checking partner stock",
  confirmed: "Preparing your order",
  ready: "Ready for pickup",
  completed: "Completed",
  cancelled: "Cancelled",
};
