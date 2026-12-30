"""Offline-testable partner packet verification for KiranaPulse Mesh.

Evaluates barcode and structured photo-extraction evidence against an ordered
product (SKU, brand, variant, pack size). Pure logic: no database writes, no
order state changes, and no customer data.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
import re
from typing import Any, Literal, Mapping, Protocol
import unicodedata


class VerificationStatus(str, Enum):
    MATCHED = "matched"
    MISMATCH = "mismatch"
    NEEDS_REVIEW = "needs_review"


class ReasonCode(str, Enum):
    BARCODE_MATCHED = "barcode_matched"
    BARCODE_SKU_MISMATCH = "barcode_sku_mismatch"
    BARCODE_UNKNOWN = "barcode_unknown"
    BARCODE_INVALID = "barcode_invalid"
    PHOTO_MATCHED = "photo_matched"
    PHOTO_UNREADABLE = "photo_unreadable"
    EXTRACTION_MALFORMED = "extraction_malformed"
    EXTRACTION_LOW_CONFIDENCE = "extraction_low_confidence"
    EXTRACTION_AMBIGUOUS = "extraction_ambiguous"
    BRAND_MISMATCH = "brand_mismatch"
    BRAND_MISSING = "brand_missing"
    VARIANT_MISMATCH = "variant_mismatch"
    VARIANT_MISSING = "variant_missing"
    PACK_SIZE_MISMATCH = "pack_size_mismatch"
    PACK_SIZE_MISSING = "pack_size_missing"
    PACK_SIZE_AMBIGUOUS = "pack_size_ambiguous"
    PACK_SIZE_INVALID = "pack_size_invalid"
    NO_EVIDENCE = "no_evidence"


EvidenceType = Literal["barcode", "photo", "barcode_then_photo", "none"]
UnitFamily = Literal["g", "ml", "count"]


@dataclass(frozen=True)
class OrderedProduct:
    sku: str
    brand: str
    variant: str
    pack_size: str

    def __post_init__(self) -> None:
        for field_name in ("sku", "brand", "variant", "pack_size"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"OrderedProduct.{field_name} must be a non-empty string")


@dataclass(frozen=True)
class PacketEvidence:
    barcode: str | None = None
    photo_ref: str | None = None
    extracted_fields: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class PackSize:
    quantity: Decimal
    unit: UnitFamily
    raw: str

    def format_canonical(self) -> str:
        normalized = self.quantity.normalize()
        # Avoid scientific notation for integers/simple decimals (e.g. 1E+3 -> 1000).
        text = format(normalized, "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return f"{text} {self.unit}"


@dataclass(frozen=True)
class VerificationResult:
    status: VerificationStatus
    reasons: tuple[ReasonCode, ...]
    evidence_type: EvidenceType
    expected_sku: str
    matched_sku: str | None = None
    normalized_expected: dict[str, str] | None = None
    normalized_observed: dict[str, str] | None = None
    details: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "reasons": [reason.value for reason in self.reasons],
            "evidence_type": self.evidence_type,
            "expected_sku": self.expected_sku,
            "matched_sku": self.matched_sku,
            "normalized_expected": self.normalized_expected,
            "normalized_observed": self.normalized_observed,
            "details": self.details,
        }


class BarcodeLookup(Protocol):
    """Injectable catalogue lookup mapping a normalized barcode to a SKU."""

    def lookup_sku(self, barcode: str) -> str | None: ...


class PacketExtractor(Protocol):
    """Injectable structured extractor returning packet fields from a photo ref."""

    def extract(self, photo_ref: str) -> Mapping[str, Any]: ...


_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
_SEPARATOR_RE = re.compile(r"[-_/]+")
_PUNCT_RE = re.compile(r"[^\w\s&]")
_MULTI_SPACE_RE = re.compile(r"\s+")
_BARCODE_STRIP_RE = re.compile(r"[\s-]+")
_BARCODE_VALID_RE = re.compile(r"^[A-Za-z0-9]{4,32}$")

_SINGLE_PACK_RE = re.compile(
    r"^\s*(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>[a-zA-Z]+)?\s*$"
)
_MULTI_PACK_RE = re.compile(r"\d\s*[xX×]\s*\d")
_MULTIPLE_MEASURE_RE = re.compile(r"\d+\s*[a-zA-Z]+.*[/|,]|\bor\b", re.IGNORECASE)

_UNIT_CONVERSIONS: dict[str, tuple[UnitFamily, Decimal]] = {
    # Mass -> grams
    "mg": ("g", Decimal("0.001")),
    "milligram": ("g", Decimal("0.001")),
    "milligrams": ("g", Decimal("0.001")),
    "g": ("g", Decimal("1")),
    "gm": ("g", Decimal("1")),
    "gms": ("g", Decimal("1")),
    "gram": ("g", Decimal("1")),
    "grams": ("g", Decimal("1")),
    "kg": ("g", Decimal("1000")),
    "kgs": ("g", Decimal("1000")),
    "kilogram": ("g", Decimal("1000")),
    "kilograms": ("g", Decimal("1000")),
    # Volume -> milliliters
    "ml": ("ml", Decimal("1")),
    "milliliter": ("ml", Decimal("1")),
    "milliliters": ("ml", Decimal("1")),
    "millilitre": ("ml", Decimal("1")),
    "millilitres": ("ml", Decimal("1")),
    "l": ("ml", Decimal("1000")),
    "lt": ("ml", Decimal("1000")),
    "ltr": ("ml", Decimal("1000")),
    "ltrs": ("ml", Decimal("1000")),
    "liter": ("ml", Decimal("1000")),
    "liters": ("ml", Decimal("1000")),
    "litre": ("ml", Decimal("1000")),
    "litres": ("ml", Decimal("1000")),
    # Count -> count
    "pc": ("count", Decimal("1")),
    "pcs": ("count", Decimal("1")),
    "piece": ("count", Decimal("1")),
    "pieces": ("count", Decimal("1")),
    "unit": ("count", Decimal("1")),
    "units": ("count", Decimal("1")),
    "pack": ("count", Decimal("1")),
    "packs": ("count", Decimal("1")),
    "pkt": ("count", Decimal("1")),
    "pkts": ("count", Decimal("1")),
    "sachet": ("count", Decimal("1")),
    "sachets": ("count", Decimal("1")),
}

_SAFE_SPELLING_MAP: dict[str, str] = {
    "wholewheat": "whole wheat",
    "multigrain": "multi grain",
    "choc": "chocolate",
    "choco": "chocolate",
}


def normalize_text(value: str) -> str:
    """Normalize safe casing, Unicode, punctuation, and minor spelling variants."""
    cleaned = unicodedata.normalize("NFKC", value)
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned)
    cleaned = cleaned.lower().strip()
    cleaned = _SEPARATOR_RE.sub(" ", cleaned)
    cleaned = _PUNCT_RE.sub("", cleaned)
    cleaned = cleaned.replace("&", " and ")
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip()
    tokens = [_SAFE_SPELLING_MAP.get(token, token) for token in cleaned.split(" ")]
    return _MULTI_SPACE_RE.sub(" ", " ".join(tokens)).strip()


def normalize_sku(sku: str) -> str:
    return unicodedata.normalize("NFKC", sku).strip().lower()


def normalize_barcode(barcode: str) -> str | None:
    cleaned = _BARCODE_STRIP_RE.sub("", unicodedata.normalize("NFKC", barcode))
    if not _BARCODE_VALID_RE.match(cleaned):
        return None
    return cleaned.upper()


def parse_pack_size(raw: str) -> tuple[PackSize | None, ReasonCode | None]:
    """Parse and canonicalize a pack size string.

    Returns ``(PackSize, None)`` on success, or ``(None, ReasonCode)`` when
    missing, ambiguous, or invalid.
    """
    cleaned = unicodedata.normalize("NFKC", raw)
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned).strip()
    if not cleaned:
        return None, ReasonCode.PACK_SIZE_MISSING

    if _MULTI_PACK_RE.search(cleaned) or _MULTIPLE_MEASURE_RE.search(cleaned):
        return None, ReasonCode.PACK_SIZE_AMBIGUOUS

    match = _SINGLE_PACK_RE.match(cleaned)
    if not match:
        return None, ReasonCode.PACK_SIZE_INVALID

    unit_raw = match.group("unit")
    if not unit_raw:
        return None, ReasonCode.PACK_SIZE_AMBIGUOUS

    unit_key = unit_raw.lower()
    conversion = _UNIT_CONVERSIONS.get(unit_key)
    if conversion is None:
        return None, ReasonCode.PACK_SIZE_INVALID

    try:
        amount = Decimal(match.group("num"))
    except InvalidOperation:
        return None, ReasonCode.PACK_SIZE_INVALID

    if amount <= 0:
        return None, ReasonCode.PACK_SIZE_INVALID

    unit_family, factor = conversion
    return PackSize(quantity=amount * factor, unit=unit_family, raw=raw), None


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_extraction_payload(
    payload: Any,
) -> tuple[dict[str, Any] | None, ReasonCode | None, str]:
    """Validate structured extractor output without coercing invalid types."""
    if not isinstance(payload, Mapping):
        return None, ReasonCode.EXTRACTION_MALFORMED, "Extraction payload must be a mapping."

    readable = payload.get("readable", True)
    if not isinstance(readable, bool):
        return None, ReasonCode.EXTRACTION_MALFORMED, "Field 'readable' must be a boolean."
    if not readable:
        return None, ReasonCode.PHOTO_UNREADABLE, "Packet photo is marked unreadable."

    ambiguous = payload.get("ambiguous", False)
    if not isinstance(ambiguous, bool):
        return None, ReasonCode.EXTRACTION_MALFORMED, "Field 'ambiguous' must be a boolean."

    confidence = payload.get("confidence")
    if confidence is not None:
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            return None, ReasonCode.EXTRACTION_MALFORMED, "Field 'confidence' must be numeric."
        if not (0.0 <= float(confidence) <= 1.0):
            return None, ReasonCode.EXTRACTION_MALFORMED, "Field 'confidence' must be between 0 and 1."

    for field_name in ("brand", "variant", "pack_size"):
        if field_name in payload and payload[field_name] is not None and not isinstance(payload[field_name], str):
            return (
                None,
                ReasonCode.EXTRACTION_MALFORMED,
                f"Field '{field_name}' must be a string or null.",
            )

    if ambiguous:
        return dict(payload), ReasonCode.EXTRACTION_AMBIGUOUS, "Extractor flagged packet text as ambiguous."

    return dict(payload), None, ""


def verify_packet(
    ordered: OrderedProduct,
    evidence: PacketEvidence,
    *,
    barcode_lookup: BarcodeLookup | None = None,
    extractor: PacketExtractor | None = None,
    min_confidence: float = 0.75,
) -> VerificationResult:
    """Verify partner packet evidence against an ordered product."""
    expected_sku = normalize_sku(ordered.sku)
    expected_brand = normalize_text(ordered.brand)
    expected_variant = normalize_text(ordered.variant)
    expected_pack, expected_pack_err = parse_pack_size(ordered.pack_size)
    if expected_pack is None:
        raise ValueError(
            f"OrderedProduct.pack_size is invalid ({ordered.pack_size!r}): {expected_pack_err}"
        )

    normalized_expected = {
        "sku": expected_sku,
        "brand": expected_brand,
        "variant": expected_variant,
        "pack_size": expected_pack.format_canonical(),
    }

    has_barcode = _is_non_empty_str(evidence.barcode)
    has_photo = evidence.extracted_fields is not None or _is_non_empty_str(evidence.photo_ref)
    prior_reasons: list[ReasonCode] = []

    if has_barcode:
        normalized_barcode = normalize_barcode(evidence.barcode or "")
        if normalized_barcode is None:
            prior_reasons.append(ReasonCode.BARCODE_INVALID)
            if not has_photo:
                return VerificationResult(
                    status=VerificationStatus.NEEDS_REVIEW,
                    reasons=tuple(prior_reasons),
                    evidence_type="barcode",
                    expected_sku=expected_sku,
                    normalized_expected=normalized_expected,
                    details="Barcode format is invalid; submit a packet photo for review.",
                )
        elif barcode_lookup is not None:
            found_sku_raw = barcode_lookup.lookup_sku(normalized_barcode)
            if _is_non_empty_str(found_sku_raw):
                found_sku = normalize_sku(found_sku_raw)
                if found_sku == expected_sku:
                    return VerificationResult(
                        status=VerificationStatus.MATCHED,
                        reasons=(ReasonCode.BARCODE_MATCHED,),
                        evidence_type="barcode",
                        expected_sku=expected_sku,
                        matched_sku=found_sku,
                        normalized_expected=normalized_expected,
                        details="Barcode maps directly to the ordered SKU.",
                    )
                return VerificationResult(
                    status=VerificationStatus.MISMATCH,
                    reasons=(ReasonCode.BARCODE_SKU_MISMATCH,),
                    evidence_type="barcode",
                    expected_sku=expected_sku,
                    matched_sku=found_sku,
                    normalized_expected=normalized_expected,
                    details=f"Barcode maps to SKU '{found_sku}', not '{expected_sku}'.",
                )
            prior_reasons.append(ReasonCode.BARCODE_UNKNOWN)
            if not has_photo:
                return VerificationResult(
                    status=VerificationStatus.NEEDS_REVIEW,
                    reasons=tuple(prior_reasons),
                    evidence_type="barcode",
                    expected_sku=expected_sku,
                    normalized_expected=normalized_expected,
                    details="Barcode is not in the catalogue; submit a packet photo for review.",
                )
        else:
            prior_reasons.append(ReasonCode.BARCODE_UNKNOWN)
            if not has_photo:
                return VerificationResult(
                    status=VerificationStatus.NEEDS_REVIEW,
                    reasons=tuple(prior_reasons),
                    evidence_type="barcode",
                    expected_sku=expected_sku,
                    normalized_expected=normalized_expected,
                    details="No barcode lookup configured; submit a packet photo for review.",
                )

    if not has_photo:
        return VerificationResult(
            status=VerificationStatus.NEEDS_REVIEW,
            reasons=(ReasonCode.NO_EVIDENCE,),
            evidence_type="none",
            expected_sku=expected_sku,
            normalized_expected=normalized_expected,
            details="No barcode or packet photo evidence provided.",
        )

    evidence_type: EvidenceType = "barcode_then_photo" if has_barcode else "photo"

    if evidence.extracted_fields is not None:
        raw_payload: Any = evidence.extracted_fields
    elif extractor is not None and evidence.photo_ref is not None:
        raw_payload = extractor.extract(evidence.photo_ref)
    else:
        return VerificationResult(
            status=VerificationStatus.NEEDS_REVIEW,
            reasons=tuple(prior_reasons + [ReasonCode.EXTRACTION_MALFORMED]),
            evidence_type=evidence_type,
            expected_sku=expected_sku,
            normalized_expected=normalized_expected,
            details="Photo reference supplied without extracted fields or an extractor.",
        )

    payload, payload_reason, payload_detail = _validate_extraction_payload(raw_payload)
    if payload is None and payload_reason is not None:
        return VerificationResult(
            status=VerificationStatus.NEEDS_REVIEW,
            reasons=tuple(prior_reasons + [payload_reason]),
            evidence_type=evidence_type,
            expected_sku=expected_sku,
            normalized_expected=normalized_expected,
            details=payload_detail,
        )

    assert payload is not None
    mismatch_reasons: list[ReasonCode] = []
    review_reasons: list[ReasonCode] = list(prior_reasons)

    if payload_reason == ReasonCode.EXTRACTION_AMBIGUOUS:
        review_reasons.append(ReasonCode.EXTRACTION_AMBIGUOUS)

    confidence = payload.get("confidence")
    if confidence is not None and float(confidence) < min_confidence:
        review_reasons.append(ReasonCode.EXTRACTION_LOW_CONFIDENCE)

    observed_brand_raw = payload.get("brand")
    observed_variant_raw = payload.get("variant")
    observed_pack_raw = payload.get("pack_size")

    observed_brand = ""
    if not _is_non_empty_str(observed_brand_raw):
        review_reasons.append(ReasonCode.BRAND_MISSING)
    else:
        observed_brand = normalize_text(observed_brand_raw)
        if observed_brand != expected_brand:
            mismatch_reasons.append(ReasonCode.BRAND_MISMATCH)

    observed_variant = ""
    if not _is_non_empty_str(observed_variant_raw):
        review_reasons.append(ReasonCode.VARIANT_MISSING)
    else:
        observed_variant = normalize_text(observed_variant_raw)
        if observed_variant != expected_variant:
            mismatch_reasons.append(ReasonCode.VARIANT_MISMATCH)

    observed_pack_str = ""
    if not _is_non_empty_str(observed_pack_raw):
        review_reasons.append(ReasonCode.PACK_SIZE_MISSING)
    else:
        observed_pack, pack_err = parse_pack_size(observed_pack_raw)
        if observed_pack is None:
            review_reasons.append(pack_err or ReasonCode.PACK_SIZE_INVALID)
        else:
            observed_pack_str = observed_pack.format_canonical()
            if (
                observed_pack.unit != expected_pack.unit
                or observed_pack.quantity != expected_pack.quantity
            ):
                mismatch_reasons.append(ReasonCode.PACK_SIZE_MISMATCH)

    normalized_observed = {
        "brand": observed_brand,
        "variant": observed_variant,
        "pack_size": observed_pack_str,
    }

    # Explicit structured field mismatches always beat similarity scores or raw text.
    if mismatch_reasons:
        return VerificationResult(
            status=VerificationStatus.MISMATCH,
            reasons=tuple(dict.fromkeys(prior_reasons + mismatch_reasons + [
                r for r in review_reasons if r not in prior_reasons
            ])),
            evidence_type=evidence_type,
            expected_sku=expected_sku,
            normalized_expected=normalized_expected,
            normalized_observed=normalized_observed,
            details="Structured packet fields conflict with the ordered product.",
        )

    non_prior_reviews = [r for r in review_reasons if r not in prior_reasons]
    if non_prior_reviews:
        return VerificationResult(
            status=VerificationStatus.NEEDS_REVIEW,
            reasons=tuple(dict.fromkeys(review_reasons)),
            evidence_type=evidence_type,
            expected_sku=expected_sku,
            normalized_expected=normalized_expected,
            normalized_observed=normalized_observed,
            details=payload_detail or "Packet photo requires manual review.",
        )

    return VerificationResult(
        status=VerificationStatus.MATCHED,
        reasons=tuple(dict.fromkeys(prior_reasons + [ReasonCode.PHOTO_MATCHED])),
        evidence_type=evidence_type,
        expected_sku=expected_sku,
        matched_sku=expected_sku,
        normalized_expected=normalized_expected,
        normalized_observed=normalized_observed,
        details="Extracted brand, variant, and pack size match the ordered product.",
    )
