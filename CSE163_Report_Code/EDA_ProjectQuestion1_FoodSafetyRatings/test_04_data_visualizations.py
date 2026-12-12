"""
Tony Hang, Jaiden Poon, Amy Li
CSE 163 A

A file that contains CSE 163 Project Exploration
Data Visualization testing code that confirms the
validity of visualizations that answer RQ1
"""

import pandas as pd

from d_data_visualizations import (
    plot_inspection_scores,
    plot_red_violations,
    create_change_table
)


def make_test_data():
    """
    Creates a small dataset with known inspection results.
    """
    return pd.DataFrame({
        "Zip Code": ["98101", "98101", "98101", "98101",
                     "98003", "98003", "98003", "98003"],
        "Year": [2021, 2021, 2025, 2025,
                 2021, 2021, 2025, 2025],
        "Inspection Score": [10, 20, 0, 10,
                             0, 10, 20, 20],
        "Type of Violation": ["RED", "BLUE", "ZERO", "RED",
                              "ZERO", "BLUE", "RED", "RED"]
    })


def test_change_table():
    """
    Tests calculated score changes and RED violation rates.
    """
    data = make_test_data()
    top_zips = ["98101", "98003"]
    table = create_change_table(data, top_zips)

    # Use ZIP codes as row labels
    table = table.set_index("ZIP Code")

    # Check that both ZIP codes and King County are included
    assert len(table) == 3

    # 98101: average score decreases from 15 to 5
    assert table.loc["98101", "2021 Score"] == 15
    assert table.loc["98101", "2025 Score"] == 5
    assert table.loc["98101", "Score Change"] == -10

    # 98101: RED violation rate stays at 50%
    assert table.loc["98101", "2021 RED %"] == 50
    assert table.loc["98101", "2025 RED %"] == 50
    assert table.loc["98101", "RED Change %"] == 0

    # 98003: average score increases from 5 to 20
    assert table.loc["98003", "2021 Score"] == 5
    assert table.loc["98003", "2025 Score"] == 20
    assert table.loc["98003", "Score Change"] == 15

    # 98003: RED violation rate increases from 0% to 100%
    assert table.loc["98003", "2021 RED %"] == 0
    assert table.loc["98003", "2025 RED %"] == 100
    assert table.loc["98003", "RED Change %"] == 100

    # King County: average score increases from 10 to 12.5
    assert table.loc["King County overall", "2021 Score"] == 10
    assert table.loc["King County overall", "2025 Score"] == 12.5
    assert table.loc["King County overall", "Score Change"] == 2.5

    # King County: RED rate increases from 25% to 75%
    assert table.loc["King County overall", "2021 RED %"] == 25
    assert table.loc["King County overall", "2025 RED %"] == 75
    assert table.loc["King County overall", "RED Change %"] == 50

    print("Summary table tests passed!")


def test_visualizations():
    """
    Tests that graphs plot the expected numerical values.
    """
    data = make_test_data()
    top_zips = ["98101", "98003"]

    # Test average violation score graph
    fig1 = plot_inspection_scores(data, top_zips)
    score_lines = fig1.axes[0].get_lines()

    assert len(score_lines) == 2
    assert list(score_lines[0].get_xdata()) == [2021, 2025]
    assert list(score_lines[0].get_ydata()) == [15, 5]
    assert list(score_lines[1].get_ydata()) == [5, 20]

    # Test critical violation rate graph
    fig2 = plot_red_violations(data, top_zips)
    red_lines = fig2.axes[0].get_lines()

    assert len(red_lines) == 2
    assert list(red_lines[0].get_ydata()) == [50, 50]
    assert list(red_lines[1].get_ydata()) == [0, 100]

    print("Visualization tests passed!")


def main():
    test_change_table()
    test_visualizations()
    print("All visualization tests passed!")


if __name__ == "__main__":
    main()
