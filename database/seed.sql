BEGIN;

INSERT INTO stores (slug, name, latitude, longitude) VALUES
    ('senthil-stores', 'Senthil Stores', 13.05880, 80.27560),
    ('murugan-provision', 'Murugan Provision Store', 13.06020, 80.27640),
    ('lakshmi-super-mart', 'Lakshmi Super Mart', 13.05620, 80.27750)
ON CONFLICT (slug) DO NOTHING;

INSERT INTO products (sku, name, pack_grams) VALUES
    ('aashirvaad-atta-1kg', 'Aashirvaad Whole Wheat Atta 1 kg', 1000),
    ('ponni-rice-1kg', 'Ponni Rice 1 kg', 1000)
ON CONFLICT (sku) DO NOTHING;

INSERT INTO inventory (store_id, product_id, price_paise, on_hand)
SELECT s.id, p.id, fixture.price, fixture.quantity
FROM (VALUES
    ('senthil-stores', 'aashirvaad-atta-1kg', 6600, 0),
    ('senthil-stores', 'ponni-rice-1kg', 7000, 12),
    ('murugan-provision', 'aashirvaad-atta-1kg', 6600, 4),
    ('lakshmi-super-mart', 'aashirvaad-atta-1kg', 6600, 3)
) AS fixture (slug, sku, price, quantity)
JOIN stores AS s ON s.slug = fixture.slug
JOIN products AS p ON p.sku = fixture.sku
ON CONFLICT (store_id, product_id) DO NOTHING;

COMMIT;
