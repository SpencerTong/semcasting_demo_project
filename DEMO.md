# Matchback — Recording Runbook

A ~35-second screen recording that tells the whole story. Have two windows ready:
a **terminal** (in this project, venv activated) and a **browser on Snowsight**.

Before you hit record:
  - `source venv/bin/activate`
  - `.env` filled in with real Snowflake creds
  - Run `python etl.py` ONCE before recording so the warehouse is awake and the
    tables exist — then re-run it on camera so it's fast and clean.

---

## 1. Show the inputs (~5 sec)
Open the two CSVs so viewers see the starting point — two separate lists, emails
in **plain text**.

```
open data/crm_records.csv data/ad_exposures.csv
```
Say: *"Here's what we start with — a customer list and an ad-exposure list, two
separate systems. Notice the emails are plain text, and some are messy —
uppercase, extra spaces."*

## 1b. (Optional, strong) Show why normalization matters (~5 sec)
```
python compare_match.py
```
Shows raw-string match (20.9%) vs normalized+hashed match (59.3%) on the SAME
dirty data — 577 real matches a naive join would lose.
Say: *"If you match raw emails, dirty data silently drops a third of your real
matches. Normalizing first recovers them."*

## 2. Run the pipeline (~10 sec)
```
python etl.py
```
Let the narration-via-stdout scroll:
```
🔍  [1/4] Extracting CSVs...
🔒  [2/4] Transforming — normalizing + SHA-256 hashing emails...
☁️   [3/4] Loading to Snowflake...
📊  [4/4] Running the matchback query...
```
Say: *"One command runs the whole ETL — it extracts the CSVs, normalizes and
one-way hashes every email, loads them into Snowflake, and runs the match."*

## 3. Show the data landed in Snowflake (~5–10 sec)
Flip to Snowsight. Run (from `match.sql`, the commented lines):
```sql
SELECT * FROM CRM_RECORDS  LIMIT 10;
SELECT * FROM AD_EXPOSURES LIMIT 10;
```
Say: *"Here's the data in Snowflake — and notice the emails are gone. They're now
one-way SHA-256 hashes. We can still match on them, but there's no readable PII
in the warehouse."*

## 4. Run the match query — the payoff (~10 sec)
In Snowsight, run the main query in `match.sql`. Pause on the result row:
`total_exposures | matched_exposures | match_rate_pct | attributed_conversions`

Say: *"And this is the payoff — the deterministic matchback. Of all ad exposures,
this many matched a known customer, that's our match rate, and these are the
conversions we can attribute."*

## 5. Closing line (optional caption)
> "~59% of ad viewers were known customers; 267 of them converted —
>  matched entirely on hashed emails, no raw PII."

(Use whatever numbers your run actually prints.)

---

### One-liner version (if you'd rather narrate the terminal only)
`python etl.py` prints all four stages AND the final results box, so you can do
the entire demo in the terminal without Snowsight if you prefer.
```
```
