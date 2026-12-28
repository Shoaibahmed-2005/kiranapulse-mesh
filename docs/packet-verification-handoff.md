# Danish's assignment

Paste the text below into your coding agent after cloning the repository.

---

Work in [kiranapulse-mesh](https://github.com/Shoaibahmed-2005/kiranapulse-mesh). Start from the latest `main`, check the current Git status and code, and read any repository instructions present. Create a branch named `feature/packet-verification`. Your assignment is to complete the partner packet-verification module and its tests. This prompt and the cloned code provide the context for this assignment.

KiranaPulse lets a neighbourhood grocer source an unavailable item from a nearby shop. The supplying shop gets the SKU and quantity. Before it accepts, we want evidence that it holds the requested brand, variant, and pack size. The current FastAPI relay endpoint accepts an exact SKU supplied by the caller. Your module will evaluate the evidence that the relay can use in a later integration.

## Deliverable

Implement a Python module under `apps/api` that compares an offered product with evidence about the packet the supplier has in hand. The ordered product includes SKU, brand, variant, and pack size. Support two evidence types.

1. A barcode mapped to the ordered SKU through a provided catalogue lookup. An unknown barcode should allow photo review. A known barcode for another SKU should be rejected.
2. Structured fields extracted from a packet photo. Validate the payload, normalize safe spelling and unit variations, and check brand, variant, and pack size explicitly. A clear mismatch should be rejected. Missing, unreadable, or ambiguous fields should return `needs_review`. Treat a one-kilogram pack and a five-kilogram pack as different even if their text is otherwise identical.

Return a typed result with `matched`, `mismatch`, or `needs_review`, plus stable reason codes. Use an injectable lookup and extraction interface so tests run offline. If a provider adapter already exists on the base branch, reuse its contract where practical. Keep this module free of database writes, order state changes, and customer data. The verification module should return evidence for the relay service to consume.

## Verification

Cover the exact barcode, unknown and wrong barcodes, exact photo match, 1 kg versus 5 kg, 1 kg versus 1000 g, wrong brand or variant, unreadable photo, malformed extraction, and missing pack size. Show that similarity cannot override conflicting structured fields. Use synthetic fixtures and mocked provider responses. Run the module tests and report the exact commands and results.

## Delivery

Keep changes scoped to the verification module, its tests, and a short example showing how the relay service calls it. Leave checkout, payment, migrations, AWS infrastructure, and the storefront outside this branch. Use documented placeholders and fixtures for local setup. Keep secrets and local environment files out of commits. Commit the verified work, push the feature branch to `origin`, and share the branch or pull request link with Shoaib. Include any remaining limitations and integration notes in the handoff.
