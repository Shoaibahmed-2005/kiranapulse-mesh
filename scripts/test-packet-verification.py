"""Offline unit tests for apps/api/packet_verification.py.

Run from the repository root:
    $env:PYTHONPATH = 'apps/api'
    python scripts/test-packet-verification.py
"""

from __future__ import annotations

from typing import Any, Mapping
import unittest

from packet_verification import (
    OrderedProduct,
    PacketEvidence,
    ReasonCode,
    VerificationStatus,
    normalize_barcode,
    normalize_text,
    parse_pack_size,
    verify_packet,
)


class FakeBarcodeLookup:
    def __init__(self, mapping: Mapping[str, str]) -> None:
        self.mapping = dict(mapping)
        self.calls: list[str] = []

    def lookup_sku(self, barcode: str) -> str | None:
        self.calls.append(barcode)
        return self.mapping.get(barcode)


class FakeExtractor:
    def __init__(self, responses: Mapping[str, Any]) -> None:
        self.responses = dict(responses)
        self.calls: list[str] = []

    def extract(self, photo_ref: str) -> Any:
        self.calls.append(photo_ref)
        return self.responses[photo_ref]


class PacketVerificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.atta_1kg = OrderedProduct(
            sku="aashirvaad-atta-1kg",
            brand="Aashirvaad",
            variant="Whole Wheat Atta",
            pack_size="1 kg",
        )
        self.lookup = FakeBarcodeLookup(
            {
                "8901725121211": "aashirvaad-atta-1kg",
                "8901725125554": "aashirvaad-atta-5kg",
            }
        )

    def test_exact_barcode_match(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(barcode="8901 7251-21211"),
            barcode_lookup=self.lookup,
        )
        self.assertEqual(result.status, VerificationStatus.MATCHED)
        self.assertEqual(result.reasons, (ReasonCode.BARCODE_MATCHED,))
        self.assertEqual(result.matched_sku, "aashirvaad-atta-1kg")
        self.assertEqual(result.evidence_type, "barcode")
        self.assertEqual(self.lookup.calls, ["8901725121211"])

    def test_wrong_barcode_rejected_even_if_photo_matches(self) -> None:
        extractor = FakeExtractor(
            {
                "photo://ok": {
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "1 kg",
                }
            }
        )
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(barcode="8901725125554", photo_ref="photo://ok"),
            barcode_lookup=self.lookup,
            extractor=extractor,
        )
        self.assertEqual(result.status, VerificationStatus.MISMATCH)
        self.assertEqual(result.reasons, (ReasonCode.BARCODE_SKU_MISMATCH,))
        self.assertEqual(result.matched_sku, "aashirvaad-atta-5kg")
        self.assertEqual(extractor.calls, [])

    def test_unknown_barcode_without_photo_allows_photo_review(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(barcode="9999999999999"),
            barcode_lookup=self.lookup,
        )
        self.assertEqual(result.status, VerificationStatus.NEEDS_REVIEW)
        self.assertEqual(result.reasons, (ReasonCode.BARCODE_UNKNOWN,))
        self.assertEqual(result.evidence_type, "barcode")

    def test_unknown_barcode_falls_back_to_matching_photo(self) -> None:
        extractor = FakeExtractor(
            {
                "photo://atta-1kg": {
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "1000 g",
                    "confidence": 0.94,
                }
            }
        )
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(barcode="9999999999999", photo_ref="photo://atta-1kg"),
            barcode_lookup=self.lookup,
            extractor=extractor,
        )
        self.assertEqual(result.status, VerificationStatus.MATCHED)
        self.assertEqual(
            result.reasons,
            (ReasonCode.BARCODE_UNKNOWN, ReasonCode.PHOTO_MATCHED),
        )
        self.assertEqual(result.evidence_type, "barcode_then_photo")

    def test_exact_photo_match_with_safe_spelling_and_case_normalization(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                extracted_fields={
                    "brand": "  aashirvaad ",
                    "variant": "Whole-Wheat  Atta",
                    "pack_size": "1.0 kg",
                    "confidence": 0.95,
                    "readable": True,
                }
            ),
        )
        self.assertEqual(result.status, VerificationStatus.MATCHED)
        self.assertEqual(result.reasons, (ReasonCode.PHOTO_MATCHED,))
        self.assertEqual(result.evidence_type, "photo")

    def test_1kg_vs_1000g_matches(self) -> None:
        for variant_text in ("1000 g", "1000g", "1000 gm", "1000 grams", "1 kg"):
            with self.subTest(pack_size=variant_text):
                result = verify_packet(
                    self.atta_1kg,
                    PacketEvidence(
                        extracted_fields={
                            "brand": "Aashirvaad",
                            "variant": "Whole Wheat Atta",
                            "pack_size": variant_text,
                        }
                    ),
                )
                self.assertEqual(result.status, VerificationStatus.MATCHED)
                self.assertEqual(result.normalized_observed["pack_size"], "1000 g")

    def test_1kg_vs_5kg_rejected(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                extracted_fields={
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "5 kg",
                    "raw_text": "Aashirvaad Whole Wheat Atta 1 kg lookalike",
                    "similarity": 0.99,
                }
            ),
        )
        self.assertEqual(result.status, VerificationStatus.MISMATCH)
        self.assertIn(ReasonCode.PACK_SIZE_MISMATCH, result.reasons)

    def test_wrong_brand_rejected_despite_high_similarity(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                extracted_fields={
                    "brand": "Pillsbury",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "1 kg",
                    "similarity": 0.98,
                    "raw_text": "Aashirvaad Whole Wheat Atta 1 kg",
                }
            ),
        )
        self.assertEqual(result.status, VerificationStatus.MISMATCH)
        self.assertIn(ReasonCode.BRAND_MISMATCH, result.reasons)

    def test_wrong_variant_rejected_despite_high_similarity(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                extracted_fields={
                    "brand": "Aashirvaad",
                    "variant": "Multigrain Atta",
                    "pack_size": "1 kg",
                    "similarity": 0.97,
                    "raw_text": "Aashirvaad Whole Wheat Atta 1 kg",
                }
            ),
        )
        self.assertEqual(result.status, VerificationStatus.MISMATCH)
        self.assertIn(ReasonCode.VARIANT_MISMATCH, result.reasons)

    def test_unreadable_photo_needs_review(self) -> None:
        extractor = FakeExtractor({"photo://blur": {"readable": False}})
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(photo_ref="photo://blur"),
            extractor=extractor,
        )
        self.assertEqual(result.status, VerificationStatus.NEEDS_REVIEW)
        self.assertEqual(result.reasons, (ReasonCode.PHOTO_UNREADABLE,))

    def test_malformed_extraction_payloads_need_review(self) -> None:
        bad_payloads: list[Any] = [
            "not-a-dict",
            ["brand", "Aashirvaad"],
            {"readable": "no"},
            {"confidence": "high"},
            {"confidence": 1.5},
            {"confidence": True},
            {"brand": ["Aashirvaad"], "variant": "Whole Wheat Atta", "pack_size": "1 kg"},
            {"brand": "Aashirvaad", "variant": 123, "pack_size": "1 kg"},
            {"brand": "Aashirvaad", "variant": "Whole Wheat Atta", "pack_size": 1000},
            {"ambiguous": "yes"},
        ]
        for payload in bad_payloads:
            with self.subTest(payload=payload):
                result = verify_packet(
                    self.atta_1kg,
                    PacketEvidence(extracted_fields=payload),
                )
                self.assertEqual(result.status, VerificationStatus.NEEDS_REVIEW)
                self.assertEqual(result.reasons, (ReasonCode.EXTRACTION_MALFORMED,))

    def test_missing_pack_size_needs_review(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                extracted_fields={
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "",
                }
            ),
        )
        self.assertEqual(result.status, VerificationStatus.NEEDS_REVIEW)
        self.assertIn(ReasonCode.PACK_SIZE_MISSING, result.reasons)

    def test_ambiguous_or_unitless_pack_size_needs_review(self) -> None:
        for bad_size, expected_reason in [
            ("1", ReasonCode.PACK_SIZE_AMBIGUOUS),
            ("2 x 500 g", ReasonCode.PACK_SIZE_AMBIGUOUS),
            ("1 kg / 5 kg", ReasonCode.PACK_SIZE_AMBIGUOUS),
            ("0 g", ReasonCode.PACK_SIZE_INVALID),
            ("family pack", ReasonCode.PACK_SIZE_INVALID),
        ]:
            with self.subTest(pack_size=bad_size):
                result = verify_packet(
                    self.atta_1kg,
                    PacketEvidence(
                        extracted_fields={
                            "brand": "Aashirvaad",
                            "variant": "Whole Wheat Atta",
                            "pack_size": bad_size,
                        }
                    ),
                )
                self.assertEqual(result.status, VerificationStatus.NEEDS_REVIEW)
                self.assertIn(expected_reason, result.reasons)

    def test_no_evidence_needs_review(self) -> None:
        result = verify_packet(self.atta_1kg, PacketEvidence())
        self.assertEqual(result.status, VerificationStatus.NEEDS_REVIEW)
        self.assertEqual(result.reasons, (ReasonCode.NO_EVIDENCE,))

    def test_low_confidence_with_exact_fields_needs_review(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                extracted_fields={
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "1 kg",
                    "confidence": 0.4,
                }
            ),
        )
        self.assertEqual(result.status, VerificationStatus.NEEDS_REVIEW)
        self.assertIn(ReasonCode.EXTRACTION_LOW_CONFIDENCE, result.reasons)

    def test_mismatch_beats_low_confidence(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                extracted_fields={
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "5 kg",
                    "confidence": 0.5,
                }
            ),
        )
        self.assertEqual(result.status, VerificationStatus.MISMATCH)
        self.assertIn(ReasonCode.PACK_SIZE_MISMATCH, result.reasons)
        self.assertIn(ReasonCode.EXTRACTION_LOW_CONFIDENCE, result.reasons)

    def test_volume_unit_conversion_and_family_mismatch(self) -> None:
        oil_1l = OrderedProduct(
            sku="sunflower-oil-1l",
            brand="Gold Winner",
            variant="Refined Sunflower Oil",
            pack_size="1 L",
        )
        ok = verify_packet(
            oil_1l,
            PacketEvidence(
                extracted_fields={
                    "brand": "Gold Winner",
                    "variant": "Refined Sunflower Oil",
                    "pack_size": "1000 ml",
                }
            ),
        )
        self.assertEqual(ok.status, VerificationStatus.MATCHED)

        wrong_unit = verify_packet(
            oil_1l,
            PacketEvidence(
                extracted_fields={
                    "brand": "Gold Winner",
                    "variant": "Refined Sunflower Oil",
                    "pack_size": "1 kg",
                }
            ),
        )
        self.assertEqual(wrong_unit.status, VerificationStatus.MISMATCH)
        self.assertIn(ReasonCode.PACK_SIZE_MISMATCH, wrong_unit.reasons)

    def test_helper_normalizers(self) -> None:
        self.assertEqual(normalize_text("Whole-Wheat\u200b & Atta!"), "whole wheat and atta")
        self.assertIsNone(normalize_barcode("!!"))
        self.assertEqual(normalize_barcode(" 8901-7251 "), "89017251")
        parsed, err = parse_pack_size("0.5 kg")
        self.assertIsNone(err)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.format_canonical(), "500 g")

    def test_result_to_dict_is_json_ready(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(barcode="8901725121211"),
            barcode_lookup=self.lookup,
        )
        payload = result.to_dict()
        self.assertEqual(payload["status"], "matched")
        self.assertEqual(payload["reasons"], ["barcode_matched"])
        self.assertEqual(payload["evidence_type"], "barcode")

    def test_blank_lookup_sku_treated_as_unknown(self) -> None:
        blank_lookup = FakeBarcodeLookup({"8901725121211": "   "})
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(barcode="8901725121211"),
            barcode_lookup=blank_lookup,
        )
        self.assertEqual(result.status, VerificationStatus.NEEDS_REVIEW)
        self.assertEqual(result.reasons, (ReasonCode.BARCODE_UNKNOWN,))

    def test_ambiguous_flag_and_missing_brand_variant_need_review(self) -> None:
        ambiguous_res = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                extracted_fields={
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "1 kg",
                    "ambiguous": True,
                }
            ),
        )
        self.assertEqual(ambiguous_res.status, VerificationStatus.NEEDS_REVIEW)
        self.assertIn(ReasonCode.EXTRACTION_AMBIGUOUS, ambiguous_res.reasons)

        missing_res = verify_packet(
            self.atta_1kg,
            PacketEvidence(extracted_fields={"pack_size": "1 kg"}),
        )
        self.assertEqual(missing_res.status, VerificationStatus.NEEDS_REVIEW)
        self.assertIn(ReasonCode.BRAND_MISSING, missing_res.reasons)
        self.assertIn(ReasonCode.VARIANT_MISSING, missing_res.reasons)

    def test_invalid_barcode_falls_back_to_photo(self) -> None:
        result = verify_packet(
            self.atta_1kg,
            PacketEvidence(
                barcode="@@##",
                extracted_fields={
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "1000 g",
                },
            ),
        )
        self.assertEqual(result.status, VerificationStatus.MATCHED)
        self.assertEqual(
            result.reasons,
            (ReasonCode.BARCODE_INVALID, ReasonCode.PHOTO_MATCHED),
        )
        self.assertEqual(result.evidence_type, "barcode_then_photo")


if __name__ == "__main__":
    unittest.main(verbosity=2)
