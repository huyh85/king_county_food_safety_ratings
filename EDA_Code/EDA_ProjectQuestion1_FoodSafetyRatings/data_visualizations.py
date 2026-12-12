"""
Tony Hang, Jaiden Poon, Amy Li
CSE 163 A

A file that contains CSE 163 Project Exploration
Data Visualization code that helps answer Research
Question 1 about food safety inspection scores and
violation rates changes across ZIP codes in King
County between 2021 and 2025
"""

import pandas as pd
import matplotlib.pyplot as plt


def plot_inspection_scores(inspections, top_zips):
    """
    Plots the average inspection score for the five ZIP codes
    with the most inspections from 2021 to 2025.
    """
    plt.figure()

    for zip_code in top_zips:
        # Get inspections for this ZIP code
        zip_data = inspections[inspections["Zip Code"] == zip_code]

        # Calculate average score for each year
        avg_scores = zip_data.groupby("Year")["Inspection Score"].mean()

        # Plot a line for this ZIP code
        plt.plot(avg_scores.index, avg_scores.values,
                 marker="o", label=zip_code)

    plt.title("Average Violation Score by ZIP Code (2021-2025)")
    plt.xlabel("Year")
    plt.ylabel("Average Violation Score")
    plt.xticks([2021, 2022, 2023, 2024, 2025])
    plt.legend(title="ZIP Code")
    plt.tight_layout()
    return plt.gcf()


def plot_red_violations(inspections, top_zips):
    """
    Plots the percentage of inspections with RED violations
    for the five ZIP codes with the most inspections.
    """
    plt.figure()

    for zip_code in top_zips:
        # Get inspections for this ZIP code
        zip_data = inspections[inspections["Zip Code"] == zip_code].copy()

        # Check which inspections have RED violations
        zip_data["Red Violation"] = (zip_data["Type of Violation"] == "RED")

        # Calculate percentage of RED violations each year
        red_rates = zip_data.groupby("Year")["Red Violation"].mean() * 100

        # Plot a line for this ZIP code
        plt.plot(red_rates.index, red_rates.values,
                 marker="o", label=zip_code)

    plt.title("Critical Violation Rate by ZIP Code (2021-2025)")
    plt.xlabel("Year")
    plt.ylabel("Inspections with RED Violations (%)")
    plt.xticks([2021, 2022, 2023, 2024, 2025])
    plt.legend(title="ZIP Code")
    plt.tight_layout()
    return plt.gcf()


def create_change_table(inspections, top_zips):
    """
    Creates table which compares inspection scores and critical
    violation rates between 2021 and 2025 across five ZIP codes
    and King County.
    """
    results = []
    areas = list(top_zips) + ["King County overall"]

    for area in areas:
        if area == "King County overall":
            zip_data = inspections
        else:
            zip_data = inspections[inspections["Zip Code"] == area]

        # seperate 2021 and 2025 inspections
        data_2021 = zip_data[zip_data["Year"] == 2021]
        data_2025 = zip_data[zip_data["Year"] == 2025]

        # mean inspection score from 2021 and 2025
        score_2021 = data_2021["Inspection Score"].mean()
        score_2025 = data_2025["Inspection Score"].mean()

        # percentage of critical RED violations
        red_2021 = (
            data_2021["Type of Violation"] == "RED"
        ).mean() * 100

        red_2025 = (
            data_2025["Type of Violation"] == "RED"
        ).mean() * 100

        # Add results to table
        results.append({
            "ZIP Code": area,
            "2021 Score": score_2021,
            "2025 Score": score_2025,
            "Score Change": score_2025 - score_2021,
            "2021 RED %": red_2021,
            "2025 RED %": red_2025,
            "RED Change %": red_2025 - red_2021
        })

    table = pd.DataFrame(results)
    return table.round(2)


def main():
    inspections = pd.read_csv("cleaned_inspections.csv")

    # Get the year from the inspection date
    inspections["Inspection Date"] = pd.to_datetime(
        inspections["Inspection Date"])
    inspections["Year"] = inspections["Inspection Date"].dt.year

    # Keep only inspections from 2021 to 2025
    inspections = inspections[
        inspections["Year"].between(2021, 2025)
    ].copy()

    # Count how many inspections each ZIP code has
    zip_counts = inspections["Zip Code"].value_counts()

    # Find the five ZIP codes with the most inspections
    zip1 = zip_counts.idxmax()
    zip_counts = zip_counts.drop(zip1)

    zip2 = zip_counts.idxmax()
    zip_counts = zip_counts.drop(zip2)

    zip3 = zip_counts.idxmax()
    zip_counts = zip_counts.drop(zip3)

    zip4 = zip_counts.idxmax()
    zip_counts = zip_counts.drop(zip4)

    zip5 = zip_counts.idxmax()

    top_zips = [zip1, zip2, zip3, zip4, zip5]
    print("Top five ZIP codes:", top_zips)

    # Create both graphs
    fig1 = plot_inspection_scores(inspections, top_zips)
    fig2 = plot_red_violations(inspections, top_zips)

    # Save figures
    fig1.savefig("inspection_scores.png")
    fig2.savefig("red_violation_rates.png")

    # Create summary table
    change_table = create_change_table(inspections, top_zips)

    print("Inspection Changes from 2021 to 2025:")
    print(change_table.to_string(index=False))

    # Save table to CSV
    change_table.to_csv("inspection_change_summary.csv", index=False)


if __name__ == "__main__":
    main()
