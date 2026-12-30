ALTER TABLE products
    ADD COLUMN IF NOT EXISTS brand text,
    ADD COLUMN IF NOT EXISTS variant text;

UPDATE products
SET brand = 'Aashirvaad', variant = 'Whole Wheat Atta'
WHERE sku = 'aashirvaad-atta-1kg' AND (brand IS NULL OR variant IS NULL);

UPDATE products
SET brand = 'Ponni', variant = 'Rice'
WHERE sku = 'ponni-rice-1kg' AND (brand IS NULL OR variant IS NULL);
