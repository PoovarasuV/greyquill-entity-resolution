
# Customer Record Similarity

A small Python implementation of `score_pair` for the Greyquill Forward Deployed Engineer Intern assignment. It compares two customer records using the supplied `PLAN` and returns a weighted similarity score with per-field evidence.

## What it does

The input records may contain spelling differences, inconsistent formatting, missing values, and names written in different orders. The implementation compares the fields defined in the starter file:

| Field | Method | Weight | Comparison |
|---|---|---:|---|
| `name` | `phonetic` | 0.25 | Order-independent token matching, initials, character similarity, and Soundex |
| `email` | `edit_distance` | 0.20 | Normalized Levenshtein similarity |
| `phone` | `normalized_phone` | 0.20 | Exact comparison after the specified phone normalization |
| `date_of_birth` | `date` | 0.20 | Calendar-date equality across supported input formats |
| `pin_code` | `exact` | 0.10 | Trimmed, case-insensitive equality |
| `city` | `exact` | 0.05 | Trimmed, case-insensitive equality |

The original `FieldComparison` and `MatchResult` dataclasses, `PLAN`, and `score_pair(a, b, plan)` function signature are retained.

## Requirements

- Python 3.10 or newer
- No third-party dependencies; only the Python standard library is used

## Run the example

1. Clone or download this repository.
2. Place the supplied `customer-records.csv` file in the repository directory. The dataset is not included in this repository.
3. Run:

```bash
python3 score_pair.py customer-records.csv R0065 R0087
```

Replace `R0065` and `R0087` with any two `record_id` values in the CSV.

### Example output

For the supplied records `R0065` and `R0087`, the command returns:

```json
{
  "record_ids": [
    "R0065",
    "R0087"
  ],
  "confidence": 0.4143,
  "algorithm": "phonetic+edit_distance+normalized_phone+date+exact",
  "field_scores": {
    "name": 1.0,
    "email": 0.8214285714285714,
    "phone": 0.0,
    "date_of_birth": 0.0,
    "pin_code": 0.0,
    "city": 0.0
  }
}
```

## Scoring approach

### Missing values

A field is compared only when both records contain a usable value. Blank strings, `None`, and common placeholders such as `N/A` are treated as missing. Missing fields are excluded from both `field_scores` and the weighted-average denominator.

### Name similarity (`phonetic`)

Names are case-folded, punctuation-normalized, and split into tokens. Token order does not matter, so surname-first and given-name-first forms can be aligned. A one-letter initial receives a strong score when it matches the beginning of a full token.

For each token pair, the implementation takes the stronger of:

- `difflib.SequenceMatcher` character similarity; and
- a Soundex agreement score.

It then finds the best one-to-one alignment between the tokens. Extra unmatched tokens reduce the score. The Soundex comparison only contributes when both tokens produce non-empty Soundex codes. This is a practical heuristic for the supplied task, not a universal phonetic model for every language or naming convention.

### Email similarity (`edit_distance`)

Email values are case-folded and whitespace is removed before calculating normalized Levenshtein similarity:

`similarity = 1 - (edit_distance / max_length)`

The result is between `0.0` and `1.0`.

### Phone normalization (`normalized_phone`)

The implementation removes spaces and hyphens, an optional `+91` prefix, and one leading zero, then compares the remaining strings exactly, as specified in the starter file. Empty normalized phone values are not treated as matches.

### Date comparison (`date`)

Recognized date strings are parsed into calendar dates before comparison. Two values score `1.0` only when they represent the same date; otherwise they score `0.0`.

### Exact comparison (`exact`)

Values are trimmed and compared without case sensitivity.

### Final confidence

The final confidence is the weighted average of the fields that could be compared:

`confidence = sum(field_score * field_weight) / sum(compared_field_weights)`

If no fields can be compared, the confidence is `0.0`. The returned score is clamped to the range `0.0` to `1.0`.

**Interpretation:** This is a similarity score, not a calibrated probability or an automatic identity decision. Similar names and emails can occur across different people, while conflicting identifiers should be reviewed carefully.

## Validation

The implementation was exercised against all 254 supplied records, scoring all 32,131 unique record pairs. The observed confidence and field scores remained within the required `0.0`–`1.0` range. All 153 distinct non-empty date strings in the supplied file were successfully parsed by the supported date formats.

The example command above was also run locally with Python 3.

## Files

- `score_pair.py` — comparison implementation and command-line entry point
- `README.md` — usage and implementation notes

## AI-tool disclosure

ChatGPT was used to help reason about comparison approaches, review edge cases, and improve the documentation. The implementation uses Python's standard library. The author should be prepared to explain and modify the code independently.
