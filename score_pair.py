
"""Pairwise customer-record similarity for the Greyquill FDE intern task.

Only Python's standard library is required.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from difflib import SequenceMatcher
from itertools import permutations
import re
import unicodedata


@dataclass
class FieldComparison:
    """How to compare one field."""
    attribute: str
    method: str
    weight: float


@dataclass
class MatchResult:
    """Similarity result for a pair of records."""
    confidence: float
    algorithm: str
    field_scores: dict[str, float]


PLAN = [
    FieldComparison("name", "phonetic", 0.25),
    FieldComparison("email", "edit_distance", 0.20),
    FieldComparison("phone", "normalized_phone", 0.20),
    FieldComparison("date_of_birth", "date", 0.20),
    FieldComparison("pin_code", "exact", 0.10),
    FieldComparison("city", "exact", 0.05),
]


def _clean_text(value: object) -> str:
    """Return normalized text, treating common placeholders as missing."""
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).strip().casefold()
    if text in {"", "nan", "none", "null", "n/a", "na", "-", "--"}:
        return ""
    return re.sub(r"\s+", " ", text)


def _name_tokens(value: object) -> list[str]:
    """Tokenize names; comma-separated surname-first names become order-neutral."""
    text = _clean_text(value).replace(",", " ")
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return [part for part in text.split() if part]


def _soundex(token: str) -> str:
    """Return a compact English-oriented Soundex key."""
    token = re.sub(r"[^a-z]", "", token.casefold())
    if not token:
        return ""
    groups = {
        **dict.fromkeys("bfpv", "1"),
        **dict.fromkeys("cgjkqsxz", "2"),
        **dict.fromkeys("dt", "3"),
        "l": "4",
        **dict.fromkeys("mn", "5"),
        "r": "6",
    }
    first = token[0].upper()
    digits: list[str] = []
    previous = groups.get(token[0], "")
    for char in token[1:]:
        code = groups.get(char, "")
        if code and code != previous:
            digits.append(code)
        previous = code
    return (first + "".join(digits) + "000")[:4]


def _token_similarity(left: str, right: str) -> float:
    if left == right:
        return 1.0
    if len(left) == 1 and right.startswith(left):
        return 0.92
    if len(right) == 1 and left.startswith(right):
        return 0.92

    edit_score = SequenceMatcher(None, left, right).ratio()

    left_code = _soundex(left)
    right_code = _soundex(right)

    phonetic_score = (
        0.90 if left_code and left_code == right_code else 0.0
    )

    return max(edit_score, phonetic_score)


def _phonetic_name_similarity(left: object, right: object) -> float:
    """Order-insensitive token matching, with support for initials and soundalikes."""
    a, b = _name_tokens(left), _name_tokens(right)
    if not a or not b:
        return 0.0
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    best = 0.0
    # Names are short; exhaustive one-to-one token alignment is inexpensive.
    for positions in permutations(range(len(long)), len(short)):
        matched = sum(
            _token_similarity(short[i], long[pos])
            for i, pos in enumerate(positions)
        )
        best = max(best, matched / max(len(a), len(b)))
    return min(1.0, max(0.0, best))


def _levenshtein_similarity(left: str, right: str) -> float:
    """Normalized Levenshtein similarity: 1 - distance / longer string length."""
    if left == right:
        return 1.0
    if not left or not right:
        return 0.0
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for i, char_left in enumerate(left, start=1):
        current = [i]
        for j, char_right in enumerate(right, start=1):
            current.append(min(
                current[-1] + 1,
                previous[j] + 1,
                previous[j - 1] + (char_left != char_right),
            ))
        previous = current
    return max(0.0, 1.0 - previous[-1] / max(len(left), len(right)))


def _normalize_phone(value: object) -> str:
    """Remove spaces/hyphens, optional +91 prefix, and one leading zero."""
    text = _clean_text(value)
    compact = re.sub(r"[\s-]", "", text)
    if compact.startswith("+91"):
        compact = compact[3:]
    if compact.startswith("0"):
        compact = compact[1:]
    return compact


_DATE_FORMATS = (
    "%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y",
    "%d-%b-%Y", "%d-%B-%Y", "%d/%m/%y", "%d.%m.%y", "%d-%m-%y",
    "%Y/%m/%d", "%Y.%m.%d",
)


def _parse_date(value: object) -> date | None:
    text = _clean_text(value)
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


def _field_similarity(left: object, right: object, method: str) -> float:
    if method == "phonetic":
        return _phonetic_name_similarity(left, right)

    if method == "edit_distance":
        return _levenshtein_similarity(
            _clean_text(left).replace(" ", ""),
            _clean_text(right).replace(" ", ""),
        )

    if method == "normalized_phone":
        first = _normalize_phone(left)
        second = _normalize_phone(right)
        return float(bool(first) and first == second)

    if method == "date":
        first, second = _parse_date(left), _parse_date(right)
        return float(
            first is not None and second is not None and first == second
        )

    if method == "exact":
        return float(_clean_text(left) == _clean_text(right))

    raise ValueError(f"Unsupported comparison method: {method!r}")


def score_pair(
    a: dict[str, object],
    b: dict[str, object],
    plan: list[FieldComparison],
) -> MatchResult:
    """Score two records using only fields populated on both sides.

    Name similarity is token-order independent and supports initials. Soundex
    agreement is combined with character similarity. Email uses normalized
    Levenshtein similarity. The remaining methods follow the starter spec.
    """
    field_scores: dict[str, float] = {}
    weighted_total = 0.0
    compared_weight = 0.0
    methods: list[str] = []

    for comparison in plan:
        left = a.get(comparison.attribute)
        right = b.get(comparison.attribute)

        if not _clean_text(left) or not _clean_text(right):
            continue

        weight = float(comparison.weight)
        if weight < 0:
            raise ValueError("Field comparison weights must be non-negative")

        score = _field_similarity(left, right, comparison.method)
        score = min(1.0, max(0.0, score))

        field_scores[comparison.attribute] = score
        weighted_total += score * weight
        compared_weight += weight

        if comparison.method not in methods:
            methods.append(comparison.method)

    confidence = (
        weighted_total / compared_weight if compared_weight > 0 else 0.0
    )

    return MatchResult(
        confidence=min(1.0, max(0.0, confidence)),
        algorithm="+".join(methods),
        field_scores=field_scores,
    )


if __name__ == "__main__":
    import argparse
    import csv
    import json

    parser = argparse.ArgumentParser(
        description="Score two records from a CSV file."
    )
    parser.add_argument("csv_file", help="Path to customer-records.csv")
    parser.add_argument("record_id_a", help="First record ID")
    parser.add_argument("record_id_b", help="Second record ID")
    args = parser.parse_args()

    with open(args.csv_file, newline="", encoding="utf-8-sig") as handle:
        records = {
            row["record_id"]: row for row in csv.DictReader(handle)
        }

    if args.record_id_a not in records or args.record_id_b not in records:
        parser.error("One or both record IDs were not found in the CSV.")

    result = score_pair(
        records[args.record_id_a],
        records[args.record_id_b],
        PLAN,
    )

    print(json.dumps({
        "record_ids": [args.record_id_a, args.record_id_b],
        "confidence": round(result.confidence, 4),
        "algorithm": result.algorithm,
        "field_scores": result.field_scores,
    }, indent=2))
