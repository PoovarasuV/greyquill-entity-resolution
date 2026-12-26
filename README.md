# Greyquill — Forward Deployed Engineer Intern assignment

This repository contains the implementation of `score_pair` for the supplied customer-record dataset.

## Requirements

- Python 3.10 or newer
- No third-party packages (standard library only)

## Run

Place the supplied `customer-records.csv` in this directory, then run this one command:

```bash
python3 score_pair.py customer-records.csv R0065 R0087
```

The command prints a JSON object containing the two record IDs, the weighted confidence, the comparison methods used, and the individual field scores. Replace the two IDs with any IDs present in the CSV.

## Comparison approach

- **Missing values:** A field is compared only when both records have a non-empty value. Missing fields are omitted from `field_scores` and from the weighted-average denominator.
- **Name (`phonetic`):** Names are case-folded, punctuation-normalized and tokenized. Token order does not matter, so `Patel, Fatima` and `Fatima Patel` align. Initials match a full token when the first letter agrees. Each token pair uses the stronger of normalized character similarity (`difflib.SequenceMatcher`) and Soundex agreement; the best one-to-one token alignment is selected. Unmatched extra tokens lower the score.
- **Email (`edit_distance`):** Case and surrounding/internal whitespace are normalized, then normalized Levenshtein similarity is calculated as `1 - edit_distance / max_length`.
- **Phone (`normalized_phone`):** Spaces and hyphens, an optional `+91` prefix, and one leading zero are removed before exact comparison, as specified in the starter file.
- **Date of birth (`date`):** Supported date formats are parsed into calendar dates before equality comparison. The supplied file's non-empty date formats are all supported.
- **PIN code and city (`exact`):** Values are trimmed and compared without case sensitivity.

The final confidence is the weighted average over fields that were actually compared. It is clamped to the required 0–1 range. The original `FieldComparison`, `MatchResult`, `PLAN`, and `score_pair` signature are retained.

## Design note

This is a similarity score, not a definitive identity decision. In particular, matching names and similar email strings should not override conflicting phone numbers or dates of birth. A production entity-resolution system would use calibrated thresholds, blocking, and human review for ambiguous pairs.
