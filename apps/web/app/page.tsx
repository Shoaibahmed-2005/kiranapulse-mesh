import type { Metadata } from "next";
import { Storefront, type Product } from "./storefront";

export const dynamic = "force-dynamic";

const demoProducts: Product[] = [
  { sku: "aashirvaad-atta-1kg", name: "Aashirvaad Whole Wheat Atta", size: "1 kg", category: "Pantry", price: 66, image: "/groceries/atta.webp", availability: "relay" },
  { sku: "ponni-rice-1kg", name: "Ponni Rice", size: "1 kg", category: "Pantry", price: 70, image: "/groceries/rice.webp", availability: "stock" },
  { sku: "milk-500ml", name: "Fresh Toned Milk", size: "500 ml", category: "Dairy", price: 28, image: "/groceries/milk.webp", availability: "stock" },
  { sku: "tomatoes-500g", name: "Local Tomatoes", size: "500 g", category: "Produce", price: 32, image: "/groceries/tomatoes.webp", availability: "stock" },
];

type Catalogue = {
  store: string;
  items: { sku: string; name: string; price_paise: number; in_stock: boolean; image_url: string | null }[];
};

async function readCatalogue(slug: string): Promise<Catalogue | null> {
  if (!process.env.API_URL) return null;

  try {
    const response = await fetch(new URL(`/stores/${encodeURIComponent(slug)}/catalogue`, process.env.API_URL), {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}

export async function generateMetadata({
  searchParams,
}: {
  searchParams: Promise<{ store?: string }>;
}): Promise<Metadata> {
  const selected = (await searchParams).store;
  const slug = typeof selected === "string" && /^[a-z0-9-]{1,100}$/.test(selected) ? selected : "senthil-stores";
  const catalogue = await readCatalogue(slug);
  const storeName = catalogue?.store ?? (slug === "senthil-stores" ? "Senthil Stores" : "Shop unavailable");
  return {
    title: `KiranaPulse | ${storeName}`,
    description: `Shop your neighbourhood groceries from ${storeName}.`,
  };
}

export default async function Page({ searchParams }: { searchParams: Promise<{ store?: string }> }) {
  const selected = (await searchParams).store;
  const slug = typeof selected === "string" && /^[a-z0-9-]{1,100}$/.test(selected) ? selected : "senthil-stores";
  const catalogue = await readCatalogue(slug);
  const products: Product[] = catalogue ? catalogue.items.map((item) => {
    const display = demoProducts.find((product) => product.sku === item.sku);
    return {
      sku: item.sku,
      name: display?.name ?? item.name,
      category: display?.category ?? "Other",
      size: display?.size,
      image: item.image_url ?? display?.image,
      price: item.price_paise / 100,
      availability: item.in_stock ? "stock" : "relay",
    };
  }) : slug === "senthil-stores" ? demoProducts : [];

  return <Storefront store={catalogue?.store ?? (slug === "senthil-stores" ? "Senthil Stores" : "Shop unavailable")}
    storeSlug={slug} products={products} preview={!catalogue} />;
}
