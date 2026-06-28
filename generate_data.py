"""
Step 2: Generate two fake CSVs for the matchback pipeline.

  crm_records.csv   -> id, name, email, zip      (known customers)
  ad_exposures.csv  -> email, campaign, timestamp, converted   (people who saw an ad)

Emails overlap on purpose (~60%) so the later match has a realistic result.
Some exposure emails are deliberately "dirty" (uppercase / extra spaces) so the
normalization step in Step 4 actually matters.
"""

import csv
import random
from faker import Faker

fake = Faker()

# --- knobs you can tune -------------------------------------------------------
NUM_CRM = 1000           # how many known customers
NUM_EXPOSURES = 1500     # how many ad-exposure rows
MATCH_RATE = 0.6         # fraction of exposures that reuse a real CRM email
CONVERT_RATE = 0.3       # fraction of exposures that converted
CAMPAIGNS = ["summer_sale", "back_to_school", "holiday"]


def generate_crm():
    """
    Build the list of known customers.

    Return a list of rows. Each row is a list: [id, name, email, zip].
    Keep it simple: id = 1..NUM_CRM.

    TODO (you write this):
      - loop NUM_CRM times
      - build each row with fake.name(), fake.email(), fake.zipcode()
      - collect rows into a list and return it
    """
    rows = []
    for i in range(1, NUM_CRM + 1):
        name = fake.name()
        email = fake.email()
        zip_code = fake.zipcode()
        rows.append([i, name, email, zip_code])
    return rows


def generate_exposures(crm_rows):
    """
    Build the ad-exposure rows. Needs the CRM rows so it can reuse real emails.

    Return a list of rows. Each row is a list:
        [email, campaign, timestamp, converted]

    TODO (you write this):
      - first, pull all CRM emails into a list (you'll sample from it)
      - loop NUM_EXPOSURES times. For each row:
          * with probability MATCH_RATE -> reuse a random CRM email (a match)
            otherwise               -> fake.email() (a non-match)
          * campaign = random.choice(CAMPAIGNS)
          * timestamp = fake.date_time_this_year()
          * converted = random.random() < CONVERT_RATE
      - (we'll add the "dirty email" twist together in a second pass)
    """
    # Pull every CRM email into its own list so we can randomly sample from it.
    # Each crm row is [id, name, email, zip], so email is at index 2.
    crm_emails = [row[2] for row in crm_rows]

    rows = []
    for _ in range(NUM_EXPOSURES):       # _ = we don't need the loop counter here
        # Coin flip: should this exposure match a real customer?
        if random.random() < MATCH_RATE:
            email = random.choice(crm_emails)   # reuse a real CRM email -> a MATCH
            email = dirty(email)                # mess it up a bit (real data is messy)
        else:
            email = fake.email()                # brand-new email -> a NON-match

        campaign = random.choice(CAMPAIGNS)
        timestamp = fake.date_time_this_year()
        converted = random.random() < CONVERT_RATE

        rows.append([email, campaign, timestamp, converted])
    return rows


def dirty(email):
    """
    Randomly distort an email the way real-world data is dirty: change case and
    add stray whitespace. The address still refers to the same person, but a
    naive raw-string join would MISS it -- which is exactly why Step 4 normalizes
    (lowercase + trim) before hashing.
    """
    choice = random.random()
    if choice < 0.33:
        return email.upper()            # "ALICE@EXAMPLE.COM"
    elif choice < 0.66:
        return "  " + email + "  "      # "  alice@example.com  "
    else:
        return email                    # leave it clean


def write_csv(path, header, rows):
    """
    Generic CSV writer. header is a list of column names, rows is a list of lists.

    TODO (you write this):
      - open(path, "w", newline="") as f
      - csv.writer(f), writerow(header), writerows(rows)
    """
    # TODO
    with open(path, 'w', newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    crm_rows = generate_crm()
    exposure_rows = generate_exposures(crm_rows)

    write_csv("data/crm_records.csv", ["id", "name", "email", "zip"], crm_rows)
    write_csv(
        "data/ad_exposures.csv",
        ["email", "campaign", "timestamp", "converted"],
        exposure_rows,
    )

    print(f"Wrote {len(crm_rows)} CRM rows and {len(exposure_rows)} exposure rows.")


if __name__ == "__main__":
    main()
