import type { Metadata } from "next";
import { Storefront, type Product } from "./storefront";

export const dynamic = "force-dynamic";

const demoProducts: Product[] = [
  { sku: "aashirvaad-atta-1kg", name: "Aashirvaad Whole Wheat Atta", size: "1 kg", category: "Pantry", price: 66, image: "/products/aashirvaad-atta-1kg.svg", availability: "relay" },
  { sku: "aashirvaad-atta-5kg", name: "Aashirvaad Whole Wheat Atta", size: "5 kg", category: "Pantry", price: 310, image: "/products/aashirvaad-atta-5kg.svg", availability: "stock" },
  { sku: "ponni-rice-1kg", name: "Ponni Boiled Rice", size: "1 kg", category: "Pantry", price: 70, image: "/products/ponni-rice-1kg.svg", availability: "stock" },
  { sku: "tata-salt-1kg", name: "Tata Salt", size: "1 kg", category: "Pantry", price: 28, image: "/products/tata-salt-1kg.svg", availability: "stock" },
  { sku: "fortune-oil-1l", name: "Fortune Sunlite Sunflower Oil", size: "1 L", category: "Pantry", price: 145, image: "/products/fortune-oil-1l.svg", availability: "relay" },
  { sku: "red-label-tea-250g", name: "Red Label Tea", size: "250 g", category: "Pantry", price: 155, image: "/products/red-label-tea-250g.svg", availability: "stock" },
  { sku: "tata-toor-dal-1kg", name: "Tata Sampann Toor Dal", size: "1 kg", category: "Pantry", price: 185, image: "/products/tata-toor-dal-1kg.svg", availability: "stock" },
  { sku: "aavin-milk-500ml", name: "Aavin Green Magic Milk", size: "500 ml", category: "Dairy", price: 24, image: "/products/aavin-milk-500ml.svg", availability: "stock" },
  { sku: "amul-butter-100g", name: "Amul Pasteurised Butter", size: "100 g", category: "Dairy", price: 60, image: "/products/amul-butter-100g.svg", availability: "relay" },
  { sku: "hatsun-curd-500g", name: "Hatsun Curd", size: "500 g", category: "Dairy", price: 42, image: "/products/hatsun-curd-500g.svg", availability: "stock" },
  { sku: "amul-paneer-200g", name: "Amul Paneer", size: "200 g", category: "Dairy", price: 95, image: "/products/amul-paneer-200g.svg", availability: "stock" },
  { sku: "red-onions-1kg", name: "Red Onions", size: "1 kg", category: "Produce", price: 44, image: "/products/red-onions-1kg.svg", availability: "stock" },
  { sku: "country-tomatoes-1kg", name: "Country Tomatoes", size: "1 kg", category: "Produce", price: 38, image: "/products/country-tomatoes-1kg.svg", availability: "stock" },
  { sku: "fresh-coriander-100g", name: "Fresh Coriander Bunch", size: "100 g", category: "Produce", price: 15, image: "/products/fresh-coriander-100g.svg", availability: "stock" },
  { sku: "green-chillies-100g", name: "Green Chillies", size: "100 g", category: "Produce", price: 18, image: "/products/green-chillies-100g.svg", availability: "stock" },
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
