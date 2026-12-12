"""
Amy Li, Tony Hang, Jaiden Poon
CSE 163 A

Analyze food safety violations before reported foodborne illness outbreaks.
"""

from pathlib import Path
import re
import textwrap

import matplotlib.pyplot as plt
import pandas as pd


# Use a consistent two-year window and identify each inspection event.
LOOKBACK_DAYS = 730
ROUTINE = "Routine Inspection/Field Review"
KEYS = ["source_url", "Business_ID", "Inspection_Serial_Num"]

# Reference counts from the team's RQ1 cleaned-dataset EDA.
# This is a county-wide reference, not a matched non-outbreak group.
COUNTY_COUNTS = {"RED": 21804, "BLUE": 11179, "ZERO": 37752}


def extract_outbreak_date(value):
    """Return the earliest explicit meal date, or NaT if unavailable."""
    if pd.isna(value):
        return pd.NaT
    # Extract complete dates from the meal date or date range.
    dates = re.findall(r"[A-Za-z]+\s+\d{1,2},\s*\d{4}", str(value))
    parsed = pd.to_datetime(dates, format="%B %d, %Y", errors="coerce")
    # Use the earliest exposure date as the cutoff.
    return parsed.min()


def filter_prior_inspections(data):
    """Keep routine inspection records 1 to 730 days before exposure."""
    data = data.copy()
    # Convert both date columns to datetime values for comparison.
    data["outbreak_date"] = data["meal_date_range"].apply(
        extract_outbreak_date
    )
    data["inspection_date"] = pd.to_datetime(
        data["Inspection Date"], format="%m/%d/%Y", errors="coerce"
    )
    # Positive differences indicate inspections before the outbreak.
    data["days_before_outbreak"] = (
        data["outbreak_date"] - data["inspection_date"]
    ).dt.days
    # Keep only routine inspections 1 to 730 days before exposure.
    eligible = (
        data["Inspection Type"].eq(ROUTINE)
        & data["days_before_outbreak"].between(1, LOOKBACK_DAYS)
    )
    return data.loc[eligible].drop_duplicates().copy()


def summarize_inspections(prior):
    """Return one row per outbreak, business, and inspection."""
    prior = prior.copy()
    # Identify critical and noncritical violations at the record level.
    prior["has_red"] = prior["Violation Type"].eq("RED")
    prior["has_blue"] = prior["Violation Type"].eq("BLUE")
    # Retain missing violation types as ZERO only if points and score are 0.
    prior["unknown"] = (
        ~prior["Violation Type"].isin(["RED", "BLUE"])
        & ~(prior["Violation Type"].isna()
            & prior["Violation Points"].eq(0)
            & prior["Inspection Score"].eq(0))
    )
    # Combine violation rows so each inspection contributes only once
    # per outbreak-business pair.
    summary = prior.groupby(KEYS, as_index=False).agg(
        food_business=("food_business", "first"),
        inspection_score=("Inspection Score", "first"),
        days_before_outbreak=("days_before_outbreak", "first"),
        has_red=("has_red", "any"),
        has_blue=("has_blue", "any"),
        unknown=("unknown", "any"),
    )
    # Assign categories in order of priority. A confirmed RED takes
    # precedence over UNKNOWN, BLUE, and ZERO.
    summary["violation_category"] = "ZERO"
    summary.loc[summary["has_blue"], "violation_category"] = "BLUE"
    summary.loc[summary["unknown"], "violation_category"] = "UNKNOWN"
    summary.loc[summary["has_red"], "violation_category"] = "RED"
    return summary


def summarize_restaurants(inspections):
    """Summarize eligible inspection histories per outbreak-business pair."""
    # Unknown inspections cannot establish absence of a RED violation.
    known = inspections.loc[
        inspections["violation_category"].ne("UNKNOWN")
    ]
    # Calculate the frequency of RED violations for each eligible pair.
    return known.groupby(
        ["source_url", "Business_ID", "food_business"], as_index=False
    ).agg(
        total_inspections=("has_red", "size"),
        has_prior_red=("has_red", "any"),
        red_rate=("has_red", "mean"),
        mean_score=("inspection_score", "mean"),
    )


def analyze_violation_types(prior):
    """Count inspections containing each specific critical violation."""
    # Count each violation description at most once per inspection event.
    red = prior.loc[prior["Violation Type"].eq("RED")]
    return red.drop_duplicates(
        subset=KEYS + ["Violation Description"]
    )["Violation Description"].value_counts().rename("inspection_count")


def save_bar(counts, title, xlabel, ylabel, path, horizontal=False):
    """Save a categorical bar chart."""
    fig, ax = plt.subplots(figsize=(9, 5))
    # Wrap long violation descriptions so they fit on horizontal charts.
    if horizontal:
        counts = counts.copy()
        counts.index = [textwrap.fill(str(x), 45) for x in counts.index]
    counts.plot(kind="barh" if horizontal else "bar", ax=ax)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if not horizontal:
        ax.tick_params(axis="x", labelrotation=0)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_results(inspections, restaurants, violations, output_dir):
    """Plot prevalence, inspection categories, violations, and scores."""
    # Show how many outbreak-business pairs had prior critical violations.
    counts = restaurants["has_prior_red"].value_counts().reindex(
        [True, False], fill_value=0
    )
    counts.index = ["Prior RED", "No prior RED recorded"]
    save_bar(counts, "Prior critical violations by outbreak-business pair",
             "Prior inspection history", "Number of pairs",
             output_dir / "prior_red_prevalence.png")
    # Compare categories using one record per inspection event.
    categories = inspections["violation_category"].value_counts().reindex(
        ["RED", "BLUE", "ZERO", "UNKNOWN"], fill_value=0
    )
    save_bar(categories, "Routine inspections before outbreaks",
             "Most severe recorded violation", "Number of inspections",
             output_dir / "prior_inspection_categories.png")
    # Examine the distribution of prior inspection scores.
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.hist(inspections["inspection_score"].dropna(), bins=10)
    ax.set_title("Inspection scores before outbreaks")
    ax.set_xlabel("Inspection score (higher = worse)")
    ax.set_ylabel("Number of inspections")
    fig.tight_layout()
    fig.savefig(output_dir / "prior_inspection_scores.png", dpi=150)
    plt.close(fig)


def compare_county(inspections, output_dir):
    """Save a percentage comparison with the RQ1 county-wide reference."""
    # Use the same inspection-level categories and percentage denominators.
    categories = ["RED", "BLUE", "ZERO"]
    county = pd.Series(COUNTY_COUNTS).reindex(categories)
    known = inspections.loc[
        inspections["violation_category"].isin(categories)
    ]
    counts = known["violation_category"].value_counts().reindex(
        categories, fill_value=0
    )
    if known.empty:
        return

    comparison = pd.DataFrame({
        "County-wide count": county,
        "Pre-outbreak count": counts,
        "County-wide percentage": county / county.sum() * 100,
        "Pre-outbreak percentage": counts / counts.sum() * 100,
    })
    comparison.to_csv(output_dir / "county_comparison.csv")

    # Plot percentages rather than raw counts because sample sizes differ.
    rates = comparison[["County-wide percentage",
                        "Pre-outbreak percentage"]].copy()
    rates.columns = [
        f"King County (n={county.sum():,})",
        f"Pre-outbreak (n={len(known)})",
    ]
    ax = rates.plot(kind="bar", figsize=(9, 5), width=0.7,
                    color=["#648EAD", "#C35D48"], rot=0)
    ax.set_title("Food safety violation rates: pre-outbreak vs. county-wide",
                 fontsize=16, pad=16)
    ax.set_xlabel("")
    ax.set_ylabel("Percentage of routine inspections", fontsize=12)
    ax.set_xticklabels(["Critical (RED)", "Noncritical only (BLUE)",
                        "No violation (ZERO)"], fontsize=10)
    ax.set_ylim(0, 115)
    ax.set_yticks(range(0, 101, 20))
    ax.legend(frameon=False, loc="upper right")
    for bars in ax.containers:
        ax.bar_label(bars, fmt="%.1f%%", padding=4, fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    fig = ax.get_figure()
    fig.text(0.5, 0.02,
             "Descriptive county-wide reference; not matched controls.",
             ha="center", fontsize=10)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(output_dir / "county_comparison.png", dpi=300)
    plt.close(fig)
    print("\nCounty-wide comparison (%):")
    print(rates.round(1))


def plot_violation_types(violations, output_dir):
    """Plot the most common critical violations before outbreaks."""
    if violations.empty:
        return

    # Select the eight most frequent descriptions and wrap long labels.
    top = violations.head(8).sort_values()
    labels = [textwrap.fill(str(label), 45) for label in top.index]

    # Use horizontal bars to accommodate detailed descriptions.
    fig, ax = plt.subplots(figsize=(11, 7))
    bars = ax.barh(labels, top.values, color="#C35D48")
    ax.set_title("Most Common Critical Violations Before Outbreaks")
    ax.set_xlabel("Number of inspections")
    ax.set_xlim(0, top.max() + 2)
    ax.bar_label(bars, padding=4)
    fig.tight_layout()
    fig.savefig(output_dir / "prior_red_types.png", dpi=300)
    plt.close(fig)


def main():
    """Load the joined data and run EDA and RQ3 analyses."""
    # Read the merged CSV produced by outbreak_inspection.py.
    root = Path(__file__).resolve().parent / "output"
    data = pd.read_csv(root / "outbreak_restaurant_inspections.csv")
    if data.empty:
        raise ValueError("No matched inspection records are available.")
    eda_dir = root / "eda"
    output_dir = root / "analysis"
    output_dir.mkdir(parents=True, exist_ok=True)
    # Describe the full joined dataset before applying the RQ3 filters.
    create_eda_outputs(data, eda_dir)

    # Restrict the analysis to eligible pre-outbreak inspections.
    prior = filter_prior_inspections(data)
    inspections = summarize_inspections(prior)
    restaurants = summarize_restaurants(inspections)
    violations = analyze_violation_types(prior)

    # Save intermediate and final tables for reviewing the calculations.
    prior.to_csv(output_dir / "prior_violation_records.csv", index=False)
    inspections.to_csv(output_dir / "prior_inspections.csv", index=False)
    restaurants.to_csv(output_dir / "prior_restaurants.csv", index=False)
    violations.to_csv(output_dir / "prior_critical_violation_types.csv")

    # Report the sample size and main findings using the correct units.
    print("\nRQ3: routine inspections in the 730 days before exposure")
    print("Matched outbreak reports:", data["source_url"].nunique())
    print("Eligible outbreak reports:", prior["source_url"].nunique())
    print("Eligible inspection-event records:", len(inspections))
    print("Eligible pairs with known classification:", len(restaurants))
    print("Pairs with prior RED:", restaurants["has_prior_red"].sum())
    print("Prior RED percentage:", restaurants["has_prior_red"].mean() * 100)
    print(inspections["violation_category"].value_counts())
    print("Mean prior inspection score:",
          inspections["inspection_score"].mean())
    print("Median prior inspection score:",
          inspections["inspection_score"].median())
    # Only create RQ3 plots when eligible inspection histories exist.
    if not inspections.empty and not restaurants.empty:
        plot_results(inspections, restaurants, violations, output_dir)
        compare_county(inspections, output_dir)
        plot_violation_types(violations, output_dir)
    print("Analysis saved to:", output_dir)


def create_eda_outputs(joined_df, output_dir):
    """Save missing-data summaries, descriptive statistics, and plots."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Calculate the number and percentage of missing values per column.
    missing_data = pd.DataFrame({
        "Missing Count": joined_df.isnull().sum(),
        "Missing Percentage (%)": (
            joined_df.isnull().sum() / len(joined_df) * 100
        ),
    })
    missing_data = missing_data.sort_values(
        by="Missing Percentage (%)", ascending=False
    )
    missing_data.to_csv(
        output_dir / "missing_data_summary.csv"
    )

    # Use one observation per inspection and outbreak for their summaries.
    unique_inspections = joined_df.drop_duplicates(
        subset=["Business_ID", "Inspection_Serial_Num"]
    )
    unique_outbreaks = joined_df.drop_duplicates(subset="source_url")
    summaries = [
        joined_df["Violation Points"].describe().rename("Violation Points"),
        unique_inspections["Inspection Score"].describe().rename(
            "Inspection Score"
        ),
    ]
    for column in ["cases", "hospitalizations", "deaths"]:
        summaries.append(unique_outbreaks[column].describe().rename(column))
    quantitative_summary = pd.DataFrame(summaries)
    quantitative_summary.to_csv(output_dir / "quantitative_summary.csv")

    # Count the values of categorical variables, including missing values.
    categorical_vars = [
        column for column in [
            "Violation Type",
            "Inspection Result",
            "Inspection Type",
            "suspected_organism",
            "status",
        ]
        if column in joined_df.columns
    ]

    for column in categorical_vars:
        print(f"\n{column}:")
        data = joined_df
        # Select the appropriate unit of observation for each variable.
        if column in {"Inspection Result", "Inspection Type"}:
            data = unique_inspections
        elif column in {"suspected_organism", "status"}:
            data = unique_outbreaks
        print(data[column].value_counts(dropna=False))

    print("\nMissing data summary:")
    print(missing_data)
    print("\nQuantitative summary:")
    print(quantitative_summary)

    # Plot violation types using counts of joined records.
    if "Violation Type" in joined_df.columns:
        counts = joined_df["Violation Type"].value_counts(
            dropna=False
        )
        plt.figure(figsize=(7, 5))
        labels = [
            "Missing" if pd.isna(value) else str(value)
            for value in counts.index
        ]
        plt.bar(labels, counts.values)
        plt.title("Distribution of Food Safety Violation Types")
        plt.xlabel("Violation Type")
        plt.ylabel("Number of Records")
        plt.tight_layout()
        plt.savefig(
            output_dir / "violation_type_distribution.png"
        )
        plt.close()

    # Plot inspection results using one row per unique inspection.
    if "Inspection Result" in joined_df.columns:
        counts = unique_inspections["Inspection Result"].value_counts(
            dropna=False
        )
        plt.figure(figsize=(7, 5))
        labels = [
            "Missing" if pd.isna(value) else str(value)
            for value in counts.index
        ]
        plt.bar(labels, counts.values)
        plt.title("Distribution of Restaurant Inspection Results")
        plt.xlabel("Inspection Result")
        plt.ylabel("Number of Inspections")
        plt.xticks(rotation=15)
        plt.tight_layout()
        plt.savefig(
            output_dir / "inspection_result_distribution.png"
        )
        plt.close()

    if "cases" in joined_df.columns:
        # Count each outbreak report once, even if it has many inspections.
        outbreak_cases = joined_df.drop_duplicates(
            subset=["source_url"]
        )["cases"].dropna()
        plt.figure(figsize=(7, 5))
        plt.hist(outbreak_cases, bins=10)
        plt.title("Distribution of Reported Foodborne Illness Cases")
        plt.xlabel("Number of Reported Cases")
        plt.ylabel("Number of Outbreak Reports")
        plt.tight_layout()
        plt.savefig(
            output_dir / "outbreak_cases_distribution.png"
        )
        plt.close()


if __name__ == "__main__":
    main()
