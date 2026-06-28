"""
Demo aside: show WHY we normalize + hash before matching.

Runs two matches over the raw CSVs (no Snowflake needed):
  1. naive raw-string match  (email == email)
  2. normalized + SHA-256 hashed match

The gap between them is the whole argument for the transform step: dirty data
(uppercase / whitespace) silently destroys matches unless you normalize first.

Run:  python compare_match.py
"""

import csv

from etl import hash_email, normalize_email


def load_emails(path):
    with open(path) as f:
        return [row["email"] for row in csv.DictReader(f)]


def main():
    crm_emails = load_emails("data/crm_records.csv")
    exposure_emails = load_emails("data/ad_exposures.csv")
    total = len(exposure_emails)

    # 1. Naive raw-string match: compare emails exactly as stored.
    crm_raw = set(crm_emails)
    raw_hits = sum(1 for e in exposure_emails if e in crm_raw)

    # 2. Normalized + hashed match: the join key we actually use.
    crm_hashed = {hash_email(e) for e in crm_emails}
    hashed_hits = sum(1 for e in exposure_emails if hash_email(e) in crm_hashed)

    print()
    print(f"  Total ad exposures: {total:,}")
    print("  " + "-" * 52)
    print(f"  {'Match strategy':<28}{'Matched':>10}{'Rate':>10}")
    print("  " + "-" * 52)
    print(f"  {'Raw string (email == email)':<28}{raw_hits:>10,}{raw_hits/total:>9.1%}")
    print(f"  {'Normalized + SHA-256 hash':<28}{hashed_hits:>10,}{hashed_hits/total:>9.1%}")
    print("  " + "-" * 52)
    recovered = hashed_hits - raw_hits
    print(f"  Real matches the naive join LOST: {recovered:,}")
    print()
    print("  Same dirty data. Normalizing before hashing recovers matches that")
    print("  a raw join drops -- and the hash keeps the warehouse free of PII.")
    print()


if __name__ == "__main__":
    main()
