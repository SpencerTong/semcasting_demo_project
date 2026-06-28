"""
The matchback ETL pipeline, end to end.

  Step 3 (Extract):   read both CSVs into Python.
  Step 4 (Transform): normalize + SHA-256 hash the email into a privacy-safe join key.
  Step 5 (Load):      push both datasets into Snowflake.
  Step 6 (Match):     deterministic join -> match rate + attributed conversions.

Run it with:  python etl.py
Reads Snowflake creds from .env (never hard-coded).

The print() lines are intentional "narration-via-stdout" so a screen recording
of this run is readable: you can watch each stage happen.
"""

import csv
import hashlib
import os

import snowflake.connector
from dotenv import load_dotenv

load_dotenv()  # pull SNOWFLAKE_* vars out of .env into the environment


# =============================================================================
# Step 3 — EXTRACT
# =============================================================================
def extract(path):
    """Read a CSV into a list of dicts, one dict per row (keys = column names)."""
    with open(path) as f:
        reader = csv.DictReader(f)
        return list(reader)


# =============================================================================
# Step 4 — TRANSFORM  (the privacy step)
# =============================================================================
def normalize_email(email):
    """Lowercase + strip whitespace so dirty variants collapse to one form.

    '  Alice@X.COM ' -> 'alice@x.com'
    """
    return email.strip().lower()


def hash_email(email):
    """Normalize, then SHA-256 hash into a 64-char hex fingerprint.

    Why hash?
      - Email is PII. Once hashed, the warehouse stores no readable addresses.
      - SHA-256 is one-way: you cannot reverse the hash back to the email.
      - It is deterministic: the SAME email ALWAYS yields the SAME hash, so two
        systems can match people WITHOUT ever sharing raw emails. This is the
        backbone of privacy-preserving identity resolution in ad-tech.
    """
    normalized = normalize_email(email)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def transform_crm(crm_rows):
    """CRM -> tuples of (id, name, zip, email_hash). Raw email is dropped."""
    out = []
    for row in crm_rows:
        out.append(
            (int(row["id"]), row["name"], row["zip"], hash_email(row["email"]))
        )
    return out


def transform_exposures(exposure_rows):
    """Exposures -> tuples of (campaign, timestamp, converted, email_hash)."""
    out = []
    for row in exposure_rows:
        converted = row["converted"] == "True"  # CSV stores the bool as text
        out.append(
            (row["campaign"], row["timestamp"], converted, hash_email(row["email"]))
        )
    return out


# =============================================================================
# Step 5 — LOAD  (into Snowflake)
# =============================================================================
def connect():
    """Open a Snowflake connection from .env creds (no warehouse/db yet —
    we create those right after connecting)."""
    required = ["SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD"]
    missing = [v for v in required if not os.getenv(v)]
    if missing:
        raise SystemExit(
            "Missing Snowflake creds in .env: "
            + ", ".join(missing)
            + "\nCopy .env.example -> .env and fill in your values."
        )
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
    )


def setup_snowflake(cur):
    """Create the compute (warehouse), storage (database/schema), and tables.
    Everything is idempotent so the demo can be re-run cleanly."""
    warehouse = os.getenv("SNOWFLAKE_WAREHOUSE", "DEMO_WH")
    database = os.getenv("SNOWFLAKE_DATABASE", "MATCHBACK")
    schema = os.getenv("SNOWFLAKE_SCHEMA", "PUBLIC")

    cur.execute(
        f"CREATE WAREHOUSE IF NOT EXISTS {warehouse} "
        "WITH WAREHOUSE_SIZE='XSMALL' AUTO_SUSPEND=60 "
        "AUTO_RESUME=TRUE INITIALLY_SUSPENDED=FALSE"
    )
    cur.execute(f"USE WAREHOUSE {warehouse}")
    cur.execute(f"CREATE DATABASE IF NOT EXISTS {database}")
    cur.execute(f"USE DATABASE {database}")
    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    cur.execute(f"USE SCHEMA {schema}")

    # Note: tables store EMAIL_HASH, not raw email -> the privacy transform is
    # visible in Snowsight.
    cur.execute(
        "CREATE OR REPLACE TABLE CRM_RECORDS ("
        "  ID INTEGER,"
        "  NAME STRING,"
        "  ZIP STRING,"
        "  EMAIL_HASH STRING"
        ")"
    )
    cur.execute(
        "CREATE OR REPLACE TABLE AD_EXPOSURES ("
        "  CAMPAIGN STRING,"
        "  TIMESTAMP STRING,"
        "  CONVERTED BOOLEAN,"
        "  EMAIL_HASH STRING"
        ")"
    )


def load_table(cur, table, columns, rows):
    """Bulk-insert rows (list of tuples) into a table via executemany."""
    placeholders = ", ".join(["%s"] * len(columns))
    col_list = ", ".join(columns)
    cur.executemany(
        f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})", rows
    )


# =============================================================================
# Step 6 — MATCH  (the payoff)
# =============================================================================
MATCH_QUERY = """
SELECT
    COUNT(*)                                            AS total_exposures,
    COUNT(c.email_hash)                                 AS matched_exposures,
    ROUND(100.0 * COUNT(c.email_hash) / COUNT(*), 1)    AS match_rate_pct,
    COUNT(CASE WHEN c.email_hash IS NOT NULL AND e.converted
               THEN 1 END)                              AS attributed_conversions
FROM AD_EXPOSURES e
LEFT JOIN (SELECT DISTINCT email_hash FROM CRM_RECORDS) c
    ON e.email_hash = c.email_hash;
"""


def run_match(cur):
    """Run the deterministic matchback join and print the result."""
    cur.execute(MATCH_QUERY)
    total, matched, rate, conversions = cur.fetchone()

    print()
    print("  ┌───────────────────────── MATCHBACK RESULTS ─────────────────────────┐")
    print(f"  │  Total ad exposures      : {total:>10,}                              │")
    print(f"  │  Matched to a customer   : {matched:>10,}                              │")
    print(f"  │  Match rate              : {rate:>9}%                               │")
    print(f"  │  Attributed conversions  : {conversions:>10,}                              │")
    print("  └─────────────────────────────────────────────────────────────────────┘")
    print()
    print(f"  Takeaway: {rate}% of ad viewers were known customers; "
          f"{conversions:,} of them converted.")


# =============================================================================
# Orchestration
# =============================================================================
def main():
    print("\n🔍  [1/4] Extracting CSVs...")
    crm_rows = extract("data/crm_records.csv")
    exposure_rows = extract("data/ad_exposures.csv")
    print(f"      read {len(crm_rows):,} CRM rows and {len(exposure_rows):,} exposure rows")

    print("🔒  [2/4] Transforming — normalizing + SHA-256 hashing emails...")
    crm_data = transform_crm(crm_rows)
    exposure_data = transform_exposures(exposure_rows)
    print(f"      sample CRM email_hash:      {crm_data[0][3]}")
    print(f"      sample exposure email_hash: {exposure_data[0][3]}")

    print("☁️   [3/4] Loading to Snowflake...")
    conn = connect()
    try:
        cur = conn.cursor()
        print("      creating warehouse / database / tables...")
        setup_snowflake(cur)
        print(f"      inserting {len(crm_data):,} rows -> CRM_RECORDS")
        load_table(cur, "CRM_RECORDS", ["ID", "NAME", "ZIP", "EMAIL_HASH"], crm_data)
        print(f"      inserting {len(exposure_data):,} rows -> AD_EXPOSURES")
        load_table(
            cur,
            "AD_EXPOSURES",
            ["CAMPAIGN", "TIMESTAMP", "CONVERTED", "EMAIL_HASH"],
            exposure_data,
        )
        conn.commit()

        print("📊  [4/4] Running the matchback query...")
        run_match(cur)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
