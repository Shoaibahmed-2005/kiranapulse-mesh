export type DemoPresetKind = "match" | "mismatch" | "review";

export type OfferPresetMeta = {
  brand: string;
  variant: string;
  pack_size: string;
  wrong_pack: string;
  defaultCost: string;
};

const KNOWN_META: Record<string, OfferPresetMeta> = {
  "aashirvaad-atta-1kg": { brand: "Aashirvaad", variant: "Whole Wheat Atta", pack_size: "1 kg", wrong_pack: "5 kg", defaultCost: "58.00" },
  "amul-butter-100g": { brand: "Amul", variant: "Pasteurised Butter", pack_size: "100 g", wrong_pack: "500 g", defaultCost: "52.00" },
  "fortune-oil-1l": { brand: "Fortune", variant: "Sunlite Sunflower Oil", pack_size: "1 L", wrong_pack: "5 L", defaultCost: "130.00" },
  "aavin-milk-500ml": { brand: "Aavin", variant: "Green Magic Milk", pack_size: "500 ml", wrong_pack: "1 L", defaultCost: "21.00" },
};

export function getOfferPresetMeta(sku: string, name: string): OfferPresetMeta {
  if (KNOWN_META[sku]) return KNOWN_META[sku];
  const isLiquid = sku.endsWith("ml") || sku.endsWith("l");
  const tokens = name.trim().split(/\s+/);
  const brand = tokens[0] || sku;
  const packMatch = name.match(/(\d+(?:\.\d+)?\s*(?:kg|g|ml|l))/i);
  const pack_size = packMatch ? packMatch[1] : isLiquid ? "1 L" : "1 kg";
  const wrong_pack = isLiquid ? "5 L" : "5 kg";
  const variant = name.replace(brand, "").replace(pack_size, "").trim() || name;
  return { brand, variant, pack_size, wrong_pack, defaultCost: "50.00" };
}

export function buildDemoVerificationPreset(
  offer: { sku: string; name: string },
  kind: DemoPresetKind,
): { unit_cost_paise: number; extracted_fields: Record<string, unknown> } {
  const meta = getOfferPresetMeta(offer.sku, offer.name);
  const extracted_fields =
    kind === "match"
      ? { brand: meta.brand, variant: meta.variant, pack_size: meta.pack_size, confidence: 0.96, readable: true }
      : kind === "mismatch"
        ? { brand: meta.brand, variant: meta.variant, pack_size: meta.wrong_pack, similarity: 0.99, readable: true }
        : { readable: false };
  return {
    unit_cost_paise: Math.round(Number(meta.defaultCost) * 100),
    extracted_fields,
  };
}
