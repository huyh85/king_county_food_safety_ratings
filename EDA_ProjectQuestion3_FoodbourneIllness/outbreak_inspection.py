"""
Amy Li, Tony Hang, Jaiden Poon
CSE 163 A

Collect, clean, and merge King County outbreak and inspection data.
"""

import argparse
from difflib import SequenceMatcher
from pathlib import Path
import re
import string
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup


# King County outbreak listing URL and request settings.
BASE_URL = (
    "https://kingcounty.gov/en/dept/dph/health-safety/"
    "disease-illness/foodborne-illness-outbreaks"
)
HEADERS = {"User-Agent": "Mozilla/5.0"}
DETAIL_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,"
        "application/xml;q=0.9,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": BASE_URL,
}
INSPECTION_FILE = "Food_Establishment_Inspection_Data_20261117.csv"


def clean_address(address):
    """Standardize an address for matching."""
    if pd.isna(address):
        return ""

    # Normalize capitalization, punctuation, and spacing for matching.
    address = str(address).upper()
    address = address.translate(
        str.maketrans("", "", string.punctuation)
    )
    return " ".join(address.split())


def scrape_outbreak_listing():
    """Scrape outbreak summaries and their detail-page URLs."""
    # Download the main outbreak listing page.
    response = requests.get(
        BASE_URL, headers=HEADERS, timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    tables = soup.find_all("table")
    outbreak_records = []

    # Extract outbreak records from the first three listing tables.
    for table in tables[:3]:
        for row in table.find_all("tr"):
            cells = row.find_all("td")
            # Skip headers and rows without all expected fields.
            if len(cells) < 4:
                continue

            # Keep only records with a link to an outbreak detail page.
            link = cells[2].find("a", href=True)
            if link is None:
                continue

            outbreak_records.append({
                "date_posted": cells[0].get_text(" ", strip=True),
                "last_updated": cells[1].get_text(" ", strip=True),
                "food_business": cells[2].get_text(" ", strip=True),
                "suspected_organism": cells[3].get_text(" ", strip=True),
                "source_url": urljoin(BASE_URL, link["href"]),
            })

    outbreak_df = pd.DataFrame(outbreak_records)
    if outbreak_df.empty:
        raise ValueError(
            "No outbreak records were found on the listing page."
        )

    return outbreak_df


def scrape_outbreak_details(outbreak_df):
    """Visit outbreak detail pages and append their table information."""
    all_details = []

    # Visit each outbreak detail page to collect additional fields.
    for _, row in outbreak_df.iterrows():
        url = row["source_url"]

        try:
            response = requests.get(
                url, headers=DETAIL_HEADERS, timeout=30
            )
            response.raise_for_status()
        except requests.RequestException as error:
            # Continue processing the remaining pages after a failed request.
            print(f"Failed to scrape {url}: {error}")
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        table = soup.find("table")
        details = {}

        if table:
            cells = table.find_all(["th", "td"])
            # Read alternating field labels and values after the first cell.
            for index in range(1, len(cells) - 1, 2):
                label = cells[index].get_text(" ", strip=True)
                value = cells[index + 1].get_text(" ", strip=True)
                details[label] = value

        # Combine the listing information with the detail-page fields.
        record = row.to_dict()
        record.update(details)
        all_details.append(record)

    if not all_details:
        raise ValueError(
            "No outbreak detail pages could be retrieved."
        )

    return pd.DataFrame(all_details)


def clean_outbreak_data(detailed_df):
    """Standardize outbreak detail fields and data types."""
    # Group different webpage labels under consistent column names.
    column_groups = {
        "cases": ["Cases"],
        "hospitalizations": ["Hospitalizations"],
        "deaths": ["Deaths"],
        "status": ["Status"],
        "location": ["Location"],
        "meal_date_range": [
            "Meal Date Range",
            "Meal Date",
            "Meal date",
            "Meal dates",
            "Meal date range",
        ],
        "illness_onset_date_range": [
            "Illness Onset Date Range",
            "Illness Onset Date",
            "Illness onset date range",
            "Illness onset date range:",
        ],
        "current_inspection_rating": [
            "Current Inspection Rating",
            "Current inspection rating",
        ],
        "date_suspected_products_were_purchased": [
            "Date suspected products were purchased:"
        ],
    }

    # Keep the original listing fields before adding detail fields.
    base_columns = [
        "date_posted",
        "last_updated",
        "food_business",
        "suspected_organism",
        "source_url",
    ]
    cleaned_df = detailed_df[base_columns].copy()

    for new_column, old_columns in column_groups.items():
        available_columns = [
            column for column in old_columns
            if column in detailed_df.columns
        ]

        # Use the first non-missing value across equivalent columns.
        if available_columns:
            cleaned_df[new_column] = (
                detailed_df[available_columns]
                .bfill(axis=1)
                .iloc[:, 0]
            )
        else:
            cleaned_df[new_column] = pd.NA

    # Convert illness counts to numbers; invalid values become missing.
    for column in ["cases", "hospitalizations", "deaths"]:
        cleaned_df[column] = pd.to_numeric(
            cleaned_df[column], errors="coerce"
        )

    # Parse publication and update dates with mixed date formats.
    for column in ["date_posted", "last_updated"]:
        cleaned_df[column] = pd.to_datetime(
            cleaned_df[column],
            format="mixed",
            errors="coerce",
        )

    # Standardize inconsistent wording of investigation statuses.
    status_mapping = {
        "investigation is complete": "Completed",
        "investigation is completed": "Completed",
        "investigation in completed": "Completed",
        "investigation is ongoing": "Ongoing",
    }
    cleaned_df["status"] = (
        cleaned_df["status"]
        .astype("string")
        .str.strip()
        .str.lower()
        .map(status_mapping)
    )

    # Normalize inspection rating labels across outbreak reports.
    rating_mapping = {
        "good": "Good",
        "okay": "Okay",
        "needs to improve": "Needs to Improve",
        "excellent": "Excellent",
        "n/a": "N/A",
        "satisfactory": "Satisfactory",
    }
    cleaned_df["current_inspection_rating"] = (
        cleaned_df["current_inspection_rating"]
        .astype("string")
        .str.strip()
        .str.lower()
        .map(rating_mapping)
    )

    # Remove extra whitespace from the remaining text fields.
    text_columns = cleaned_df.select_dtypes(
        include=["object", "string"]
    ).columns
    for column in text_columns:
        cleaned_df[column] = cleaned_df[column].astype(
            "string"
        ).str.strip()

    if cleaned_df["source_url"].isna().any():
        raise ValueError("Some outbreak records are missing URLs.")

    return cleaned_df


# Normalize common street abbreviations without changing clean_address().
ADDRESS_WORDS = {
    "AVENUE": "AVE", "STREET": "ST", "ROAD": "RD",
    "BOULEVARD": "BLVD", "DRIVE": "DR", "PLACE": "PL",
    "PARKWAY": "PKWY", "COURT": "CT", "LANE": "LN",
    "WY": "WAY", "NORTH": "N", "SOUTH": "S",
    "EAST": "E", "WEST": "W", "NORTHEAST": "NE",
    "NORTHWEST": "NW", "SOUTHEAST": "SE", "SOUTHWEST": "SW",
}
STREET_PATTERN = re.compile(
    r"^\d+\s+(?:[A-Z0-9]+\s+)+?"
    r"(?:AVE|ST|RD|BLVD|DR|PL|PKWY|CT|LN|WAY|HWY|CIR|TER)"
    r"(?:\s+(?:NE|NW|SE|SW|N|S|E|W))?(?=\s|$)"
)
MATCH_COLUMNS = [
    "source_url", "food_business", "location", "Name",
    "inspection_address", "City", "Zip Code", "Business_ID",
    "Classification", "address_agrees", "name_agrees",
    "name_match_method", "name_similarity", "match_status",
]


def normalize_words(value):
    """Normalize punctuation and whitespace for word-based matching."""
    if pd.isna(value):
        return ""
    value = str(value).upper().replace("’", "'").replace("'", "")
    return " ".join(re.findall(r"[A-Z0-9]+", value))


def normalize_location(value):
    """Standardize street abbreviations and directions."""
    return " ".join(
        ADDRESS_WORDS.get(word, word)
        for word in normalize_words(value).split()
    )


def street_address(value):
    """Extract a street number and street name, excluding unit numbers."""
    normalized = normalize_location(value)
    # Some addresses put a unit letter before the street direction.
    normalized = re.sub(
        r"^(\d+)\s+(?![NSEW]\b)[A-Z]\s+"
        r"(?=(?:NE|NW|SE|SW|N|S|E|W) )",
        r"\1 ", normalized
    )
    match = STREET_PATTERN.match(normalized)
    return match.group() if match else ""


def normalize_name(value):
    """Normalize business names, ignoring trailing chain store numbers."""
    if pd.isna(value):
        return ""
    value = re.sub(r"\s*#\s*\d+\s*$", "", str(value))
    return normalize_words(value)


def contains_words(text, phrase):
    """Check for complete words rather than arbitrary substrings."""
    return bool(phrase) and f" {phrase} " in f" {text} "


# Generic trailing descriptors are not sufficient to identify a business.
NAME_SUFFIXES = {"RESTAURANT", "CUISINE", "CAFE", "KITCHEN", "BAR"}
SIMILARITY_THRESHOLD = 0.90


def name_core(name):
    """Remove generic trailing descriptors from sufficiently long names."""
    words = name.split()
    while len(words) > 2 and words[-1] in NAME_SUFFIXES:
        words.pop()
    return " ".join(words)


def names_related(first, second):
    """Return the strongest supported name match method, or an empty string."""
    if not first or not second:
        return ""
    if first == second:
        return "exact"
    if (len(first.split()) >= 2 and contains_words(second, first)
            or len(second.split()) >= 2 and contains_words(first, second)):
        return "partial"
    first_core = name_core(first)
    second_core = name_core(second)
    if first_core == second_core and len(first_core.split()) >= 2:
        return "descriptor"
    # Require both a high string similarity and shared identifying words.
    shared = (set(first.split()) & set(second.split())) - NAME_SUFFIXES
    if (len(shared) >= 2 and first.split()[0] == second.split()[0]
            and SequenceMatcher(None, first, second).ratio()
            >= SIMILARITY_THRESHOLD):
        return "similar"
    return ""


def find_match_candidates(inspections, outbreaks):
    """Find possible matches using street, city, ZIP and business name."""
    columns = [
        "Business_ID", "Name", "Address", "City", "Zip Code",
        "Classification",
    ]
    businesses = inspections[columns].dropna(
        subset=["Business_ID"]
    ).drop_duplicates().copy()
    businesses["street"] = businesses["Address"].apply(street_address)
    businesses["name_key"] = businesses["Name"].apply(normalize_name)
    businesses["city_key"] = businesses["City"].apply(normalize_words)
    businesses["zip_key"] = businesses["Zip Code"].astype(
        "string"
    ).str.extract(r"(\d{5})", expand=False).fillna("")
    candidates = []

    # Compare unique business records rather than every violation row.
    for outbreak in outbreaks.itertuples(index=False):
        location = normalize_location(outbreak.location)
        name = normalize_name(outbreak.food_business)
        zip_codes = re.findall(r"\bWA (\d{5})\b", location)
        # Reports listing multiple locations cannot be assigned to one site.
        multiple_locations = len(zip_codes) > 1

        for business in businesses.itertuples(index=False, name=None):
            business_id, label, address, city, zip_code, kind = business[:6]
            street, name_key, city_key, zip_key = business[6:]
            street_agrees = contains_words(location, street)
            city_agrees = contains_words(location, city_key)
            zip_agrees = not zip_codes or zip_key in zip_codes
            address_agrees = street_agrees and city_agrees and zip_agrees
            # Only compute name similarity for plausible address candidates.
            method = names_related(name, name_key) if street_agrees else ""
            name_agrees = bool(method) or bool(name and name == name_key)

            # Retain address candidates and exact-name candidates for audit.
            if not street_agrees and not name_agrees:
                continue
            status = "review"
            # Approximate names require a confirmed ZIP as well as city.
            if (address_agrees and method and not multiple_locations
                    and (method == "exact" or bool(zip_codes))):
                status = "eligible"
            candidates.append({
                "source_url": outbreak.source_url,
                "food_business": outbreak.food_business,
                "location": outbreak.location,
                "Name": label,
                "inspection_address": address,
                "City": city,
                "Zip Code": zip_code,
                "Business_ID": business_id,
                "Classification": kind,
                "address_agrees": address_agrees,
                "name_agrees": name_agrees,
                "name_match_method": method,
                "name_similarity": round(
                    SequenceMatcher(None, name, name_key).ratio(), 3
                ),
                "match_status": status,
            })

    return pd.DataFrame(candidates, columns=MATCH_COLUMNS).drop_duplicates()


def select_matches(candidates):
    """Accept only reports with one eligible business identifier."""
    candidates = candidates.copy()
    eligible = candidates["match_status"].eq("eligible")
    counts = candidates.loc[eligible].groupby(
        "source_url"
    )["Business_ID"].nunique()
    unique = candidates["source_url"].map(counts).eq(1)
    candidates["match_status"] = "review"
    candidates.loc[eligible & ~unique, "match_status"] = "ambiguous"
    candidates.loc[eligible & unique, "match_status"] = "automatic"
    matches = candidates.loc[
        candidates["match_status"].eq("automatic")
    ].copy()
    return matches, candidates


def match_outbreaks_to_inspections(inspections, outbreaks,
                                   review_path=None):
    """Join accepted business IDs to the corresponding outbreak report."""
    candidates = find_match_candidates(inspections, outbreaks)
    matches, candidates = select_matches(candidates)

    # Export all candidates so uncertain links can be reviewed separately.
    if review_path is not None:
        candidates.to_csv(review_path, index=False)

    # Use source_url instead of restaurant name to keep events separate.
    links = matches[["source_url", "Business_ID"]].drop_duplicates()
    matched_inspections = inspections.merge(
        links, on="Business_ID", how="inner"
    )
    joined_df = matched_inspections.merge(
        outbreaks.drop_duplicates(subset="source_url"),
        on="source_url", how="inner", validate="many_to_one"
    )
    return matches, joined_df


def main():
    """Run outbreak scraping, matching, and CSV exports."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--use-saved-outbreaks", action="store_true",
        help="Reuse the cleaned outbreak CSV instead of scraping again."
    )
    args = parser.parse_args()

    # Locate input and output files relative to this script.
    project_dir = Path(__file__).resolve().parent
    output_dir = project_dir / "output"
    inspection_path = project_dir / INSPECTION_FILE

    # Check that the required inspection CSV is available.
    if not inspection_path.exists():
        raise FileNotFoundError(
            f"Could not find {INSPECTION_FILE}. "
            "Place the inspection CSV in the same folder as this script."
        )

    # Load the inspection data and verify required columns.
    inspections = pd.read_csv(
        inspection_path,
        dtype={"Parcel Number": str, "Business_ID": str, "Zip Code": str}
    )
    required_columns = {
        "Name",
        "Classification",
        "Zip Code",
        "Address",
        "City",
        "Business_ID",
        "Inspection_Serial_Num",
    }
    missing_columns = required_columns.difference(
        inspections.columns
    )
    if missing_columns:
        raise ValueError(
            "The inspection CSV is missing required columns: "
            + ", ".join(sorted(missing_columns))
        )

    # Collect outbreak reports or reuse the previously saved dataset.
    output_dir.mkdir(parents=True, exist_ok=True)
    outbreak_path = output_dir / "king_county_foodborne_outbreaks.csv"
    if args.use_saved_outbreaks:
        outbreaks = pd.read_csv(outbreak_path)
    else:
        outbreak_df = scrape_outbreak_listing()
        detailed_df = scrape_outbreak_details(outbreak_df)
        outbreaks = clean_outbreak_data(detailed_df)
        outbreaks.to_csv(outbreak_path, index=False, encoding="utf-8-sig")
    print(f"Outbreak records collected: {len(outbreaks)}")

    # Export matching diagnostics without applying any manual decisions.
    review_path = output_dir / "outbreak_match_candidates.csv"
    print("Matching outbreak locations and business names...")
    address_matches, joined_df = match_outbreaks_to_inspections(
        inspections, outbreaks, review_path
    )

    unmatched = outbreaks.loc[
        ~outbreaks["source_url"].isin(address_matches["source_url"])
    ]
    unmatched.to_csv(output_dir / "unmatched_outbreaks.csv", index=False)
    print("Outbreak reports matched:", address_matches["source_url"].nunique())
    print("Outbreak reports unmatched:", unmatched["source_url"].nunique())

    # Report matching coverage and the number of inspection records.
    print(
        "Restaurants matched:",
        address_matches["food_business"].nunique(),
    )
    print(
        "Unique Business IDs:",
        address_matches["Business_ID"].nunique(),
    )
    print(
        "Unmatched restaurants:",
        outbreaks["food_business"].nunique()
        - address_matches["food_business"].nunique(),
    )
    print("Inspection records:", len(joined_df))
    print(
        "Unique inspections:",
        joined_df["Inspection_Serial_Num"].nunique(),
    )

    # Export candidate matches and the joined inspection dataset.
    address_matches.to_csv(
        output_dir / "outbreak_address_matches.csv",
        index=False,
    )
    joined_df.to_csv(
        output_dir / "outbreak_restaurant_inspections.csv",
        index=False,
    )

    if joined_df.empty:
        print("No accepted matches. Review the candidate CSV first.")
    print(f"\nAll output files saved in: {output_dir}")


# Run the workflow only when this file is executed directly.
if __name__ == "__main__":
    main()
