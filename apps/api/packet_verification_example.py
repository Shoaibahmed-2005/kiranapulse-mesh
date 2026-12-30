"""Example showing how the relay service can call packet_verification.

This module is standalone documentation/example code. It performs no database
writes and does not modify apps/api/relay.py.
"""

from __future__ import annotations

from typing import Any, Mapping

from packet_verification import (
    OrderedProduct,
    PacketEvidence,
    VerificationResult,
    VerificationStatus,
    verify_packet,
)


class InMemoryBarcodeLookup:
    """Placeholder catalogue lookup for local demos and offline integration."""

    def __init__(self, sku_by_barcode: Mapping[str, str]) -> None:
        self._sku_by_barcode = {k.strip().upper(): v for k, v in sku_by_barcode.items()}

    def lookup_sku(self, barcode: str) -> str | None:
        return self._sku_by_barcode.get(barcode.strip().upper())


class StaticPhotoExtractor:
    """Placeholder extractor returning pre-canned structured fields by photo ref."""

    def __init__(self, payloads: Mapping[str, Mapping[str, Any]]) -> None:
        self._payloads = dict(payloads)

    def extract(self, photo_ref: str) -> Mapping[str, Any]:
        return self._payloads[photo_ref]


def evaluate_partner_offer(
    ordered: OrderedProduct,
    evidence: PacketEvidence,
    barcode_lookup: InMemoryBarcodeLookup,
    extractor: StaticPhotoExtractor,
) -> dict[str, Any]:
    """Example adapter that a relay endpoint could call before reserving stock."""
    result: VerificationResult = verify_packet(
        ordered,
        evidence,
        barcode_lookup=barcode_lookup,
        extractor=extractor,
    )
    can_auto_accept = result.status == VerificationStatus.MATCHED
    return {
        "can_auto_accept": can_auto_accept,
        "verification": result.to_dict(),
    }


if __name__ == "__main__":
    product = OrderedProduct(
        sku="aashirvaad-atta-1kg",
        brand="Aashirvaad",
        variant="Whole Wheat Atta",
        pack_size="1 kg",
    )
    lookup = InMemoryBarcodeLookup(
        {
            "8901725121211": "aashirvaad-atta-1kg",
            "8901725125554": "aashirvaad-atta-5kg",
        }
    )
    extractor = StaticPhotoExtractor(
        {
            "photo://packet-1kg": {
                "brand": "Aashirvaad",
                "variant": "Whole Wheat Atta",
                "pack_size": "1000 g",
                "confidence": 0.96,
                "readable": True,
            },
            "photo://packet-5kg": {
                "brand": "Aashirvaad",
                "variant": "Whole Wheat Atta",
                "pack_size": "5 kg",
                "confidence": 0.99,
                "readable": True,
                "similarity": 0.97,
            },
        }
    )

    for label, evidence in [
        ("exact barcode", PacketEvidence(barcode="8901725121211")),
        ("unknown barcode + 1000 g photo", PacketEvidence(barcode="0000000000000", photo_ref="photo://packet-1kg")),
        ("wrong pack size photo", PacketEvidence(photo_ref="photo://packet-5kg")),
    ]:
        print(f"=== {label} ===")
        print(evaluate_partner_offer(product, evidence, lookup, extractor))
