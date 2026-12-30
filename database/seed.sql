BEGIN;

INSERT INTO stores (slug, name, latitude, longitude, address_line, area_label, pincode, relay_radius_m) VALUES
    ('senthil-stores', 'Senthil Stores', 13.05880, 80.27560, 'Triplicane High Road, near Big Mosque', 'Triplicane, Chennai', '600005', 1000),
    ('murugan-provision', 'Murugan Provision Store', 13.06020, 80.27640, 'Pycrofts Road, Triplicane', 'Triplicane, Chennai', '600005', 1000),
    ('lakshmi-super-mart', 'Lakshmi Super Mart', 13.05620, 80.27750, 'Bharathi Salai, Triplicane', 'Triplicane, Chennai', '600005', 1000)
ON CONFLICT (slug) DO UPDATE SET
    latitude = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude,
    address_line = EXCLUDED.address_line,
    area_label = EXCLUDED.area_label,
    pincode = EXCLUDED.pincode,
    relay_radius_m = EXCLUDED.relay_radius_m;

INSERT INTO products (sku, name, pack_grams, brand, variant) VALUES
    -- Pantry (7)
    ('aashirvaad-atta-1kg', 'Aashirvaad Whole Wheat Atta 1 kg', 1000, 'Aashirvaad', 'Whole Wheat Atta'),
    ('aashirvaad-atta-5kg', 'Aashirvaad Whole Wheat Atta 5 kg', 5000, 'Aashirvaad', 'Whole Wheat Atta'),
    ('ponni-rice-1kg', 'Ponni Boiled Rice 1 kg', 1000, 'Ponni', 'Boiled Rice'),
    ('tata-salt-1kg', 'Tata Salt 1 kg', 1000, 'Tata', 'Iodised Salt'),
    ('fortune-oil-1l', 'Fortune Sunlite Sunflower Oil 1 L', 1000, 'Fortune', 'Sunlite Sunflower Oil'),
    ('red-label-tea-250g', 'Red Label Tea 250 g', 250, 'Red Label', 'Natural Care Tea'),
    ('tata-toor-dal-1kg', 'Tata Sampann Toor Dal 1 kg', 1000, 'Tata Sampann', 'Unpolished Toor Dal'),
    -- Dairy (4)
    ('aavin-milk-500ml', 'Aavin Green Magic Milk 500 ml', 500, 'Aavin', 'Green Magic Milk'),
    ('amul-butter-100g', 'Amul Pasteurised Butter 100 g', 100, 'Amul', 'Pasteurised Butter'),
    ('hatsun-curd-500g', 'Hatsun Curd 500 g', 500, 'Hatsun', 'Fresh Curd'),
    ('amul-paneer-200g', 'Amul Paneer 200 g', 200, 'Amul', 'Malai Paneer'),
    -- Produce (4)
    ('red-onions-1kg', 'Red Onions 1 kg', 1000, 'Farm Fresh', 'Red Onions'),
    ('country-tomatoes-1kg', 'Country Tomatoes 1 kg', 1000, 'Farm Fresh', 'Country Tomatoes'),
    ('fresh-coriander-100g', 'Fresh Coriander Bunch 100 g', 100, 'Farm Fresh', 'Coriander Bunch'),
    ('green-chillies-100g', 'Green Chillies 100 g', 100, 'Farm Fresh', 'Green Chillies')
ON CONFLICT (sku) DO UPDATE SET
    name = EXCLUDED.name,
    pack_grams = EXCLUDED.pack_grams,
    brand = EXCLUDED.brand,
    variant = EXCLUDED.variant;

-- Canonical demo inventory: 3 hero stockouts at senthil-stores
-- (aashirvaad-atta-1kg, amul-butter-100g, fortune-oil-1l),
-- all stocked at BOTH murugan-provision (178 m) and lakshmi-super-mart (355 m).
INSERT INTO inventory (store_id, product_id, price_paise, on_hand, reserved)
SELECT s.id, p.id, fixture.price, fixture.quantity, 0
FROM (VALUES
    -- Senthil Stores (all 15 SKUs; 3 stockouts for mesh relay demos)
    ('senthil-stores', 'aashirvaad-atta-1kg', 6600, 0),
    ('senthil-stores', 'aashirvaad-atta-5kg', 31000, 6),
    ('senthil-stores', 'ponni-rice-1kg', 7000, 12),
    ('senthil-stores', 'tata-salt-1kg', 2800, 18),
    ('senthil-stores', 'fortune-oil-1l', 14500, 0),
    ('senthil-stores', 'red-label-tea-250g', 15500, 8),
    ('senthil-stores', 'tata-toor-dal-1kg', 18500, 10),
    ('senthil-stores', 'aavin-milk-500ml', 2400, 20),
    ('senthil-stores', 'amul-butter-100g', 6000, 0),
    ('senthil-stores', 'hatsun-curd-500g', 4200, 12),
    ('senthil-stores', 'amul-paneer-200g', 9500, 6),
    ('senthil-stores', 'red-onions-1kg', 4400, 15),
    ('senthil-stores', 'country-tomatoes-1kg', 3800, 14),
    ('senthil-stores', 'fresh-coriander-100g', 1500, 12),
    ('senthil-stores', 'green-chillies-100g', 1800, 12),
    -- Murugan Provision Store (primary nearby partner, 178 m)
    ('murugan-provision', 'aashirvaad-atta-1kg', 6600, 6),
    ('murugan-provision', 'aashirvaad-atta-5kg', 31000, 4),
    ('murugan-provision', 'ponni-rice-1kg', 7000, 8),
    ('murugan-provision', 'tata-salt-1kg', 2800, 10),
    ('murugan-provision', 'fortune-oil-1l', 14500, 6),
    ('murugan-provision', 'amul-butter-100g', 6000, 6),
    ('murugan-provision', 'aavin-milk-500ml', 2400, 8),
    ('murugan-provision', 'hatsun-curd-500g', 4200, 6),
    -- Lakshmi Super Mart (failover partner, 355 m)
    ('lakshmi-super-mart', 'aashirvaad-atta-1kg', 6600, 6),
    ('lakshmi-super-mart', 'aashirvaad-atta-5kg', 31000, 5),
    ('lakshmi-super-mart', 'fortune-oil-1l', 14500, 6),
    ('lakshmi-super-mart', 'amul-butter-100g', 6000, 6),
    ('lakshmi-super-mart', 'red-label-tea-250g', 15500, 5),
    ('lakshmi-super-mart', 'tata-toor-dal-1kg', 18500, 6),
    ('lakshmi-super-mart', 'amul-paneer-200g', 9500, 5)
) AS fixture (slug, sku, price, quantity)
JOIN stores AS s ON s.slug = fixture.slug
JOIN products AS p ON p.sku = fixture.sku
ON CONFLICT (store_id, product_id) DO UPDATE SET
    price_paise = EXCLUDED.price_paise,
    on_hand = EXCLUDED.on_hand,
    reserved = 0;

COMMIT;
