"""
Amy Li, Tony Hang, Jaiden Poon
CSE 163 A

Test outbreak date parsing, prior inspection filtering, and summaries.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import matplotlib
import pandas as pd
from outbreak_analysis import (
    analyze_violation_types, extract_outbreak_date, filter_prior_inspections,
    summarize_inspections, summarize_restaurants, compare_county,
    plot_violation_types, create_eda_outputs,
)

matplotlib.use('Agg')


def sample_data():
    data = pd.DataFrame({
        'source_url': ['report'] * 6,
        'Business_ID': ['A'] * 6,
        'food_business': ['Example'] * 6,
        'Inspection_Serial_Num': ['1', '1', '2', '3', '4', '5'],
        'Inspection Date': [
            '01/01/2025',
            '01/01/2025',
            '06/01/2025',
            '01/01/2026',
            '01/01/2023',
            '07/01/2025',
        ],
        'meal_date_range': ['January 1, 2026'] * 6,
        'Inspection Type': (
            ['Routine Inspection/Field Review'] * 5
            + ['Return Inspection']
        ),
        'Violation Type': ['RED', 'BLUE', None, 'RED', 'RED', 'RED'],
        'Violation Description': ['A', 'B', None, 'A', 'A', 'A'],
        'Violation Points': [10, 5, 0, 10, 10, 10],
        'Inspection Score': [15, 15, 0, 10, 10, 10],
    })
    return data


def test_date_range():
    date = extract_outbreak_date('July 2, 2024 – July 5, 2024')
    assert date == pd.Timestamp('2024-07-02')
    assert pd.isna(extract_outbreak_date(None))
    assert pd.isna(extract_outbreak_date('Unknown'))


def test_prior_filter():
    data = sample_data()
    prior = filter_prior_inspections(data)
    assert prior['Inspection_Serial_Num'].tolist() == ['1', '1', '2']


def test_inspection_summary():
    data = sample_data()
    summary = summarize_inspections(filter_prior_inspections(data))
    assert len(summary) == 2
    assert summary['violation_category'].tolist() == ['RED', 'ZERO']


def test_restaurant_summary():
    data = sample_data()
    summary = summarize_inspections(filter_prior_inspections(data))
    restaurants = summarize_restaurants(summary)
    assert restaurants.iloc[0]['has_prior_red']
    assert restaurants.iloc[0]['red_rate'] == 0.5


def test_violation_counts():
    data = sample_data()
    prior = filter_prior_inspections(data)
    prior = pd.concat([prior, prior])
    counts = analyze_violation_types(prior)
    assert counts.to_dict() == {'A': 1}


def test_unknown_classification():
    data = sample_data()
    prior = filter_prior_inspections(data)
    prior.loc[prior['Inspection_Serial_Num'].eq('2'), 'Inspection Score'] = 5
    summary = summarize_inspections(prior)
    assert summary['violation_category'].tolist() == ['RED', 'UNKNOWN']


def test_filter_boundaries():
    """Include days 1 and 730, but exclude days 0 and 731."""
    data = sample_data()
    sample = pd.concat([data.iloc[[0]]] * 5, ignore_index=True)
    sample['Inspection_Serial_Num'] = ['a', 'b', 'c', 'd', 'e']
    exposure = pd.Timestamp('2026-01-01')
    sample['Inspection Date'] = [
        (exposure - pd.Timedelta(days=d)).strftime('%m/%d/%Y')
        for d in [1, 730, 0, 731, -1]
    ]
    prior = filter_prior_inspections(sample)
    assert prior['Inspection_Serial_Num'].tolist() == ['a', 'b']


def test_blue_only():
    """An inspection with only BLUE violations is classified BLUE."""
    data = sample_data()
    prior = filter_prior_inspections(data.iloc[[1]])
    summary = summarize_inspections(prior)
    assert summary['violation_category'].tolist() == ['BLUE']


def test_separate_outbreak_events():
    """The same inspection can belong to distinct outbreak events."""
    data = sample_data()
    first = data.iloc[[0]].copy()
    second = first.copy()
    second['source_url'] = 'other-report'
    prior = filter_prior_inspections(pd.concat([first, second]))
    inspections = summarize_inspections(prior)
    assert len(inspections) == 2
    assert len(summarize_restaurants(inspections)) == 2


def test_county_comparison():
    """Check percentages, zero counts, and exclusion of UNKNOWN."""
    sample = pd.DataFrame({
        'violation_category': ['RED', 'RED', 'ZERO', 'UNKNOWN']
    })
    with TemporaryDirectory() as folder:
        output = Path(folder)
        compare_county(sample, output)
        result = pd.read_csv(output / 'county_comparison.csv', index_col=0)
        assert result.index.tolist() == ['RED', 'BLUE', 'ZERO']
        assert result['Pre-outbreak count'].tolist() == [2, 0, 1]
        assert abs(
            result.loc['RED', 'Pre-outbreak percentage'] - 200 / 3
        ) < 1e-07
        assert abs(
            result.loc['RED', 'County-wide percentage'] - 21804 / 70735 * 100
        ) < 1e-07
        for column in ['County-wide percentage', 'Pre-outbreak percentage']:
            assert abs(result[column].sum() - 100) < 1e-07
        assert (output / 'county_comparison.png').stat().st_size > 0


def test_county_comparison_unknown_only():
    """Avoid dividing by zero when no categories are known."""
    sample = pd.DataFrame({'violation_category': ['UNKNOWN']})
    with TemporaryDirectory() as folder:
        output = Path(folder)
        compare_county(sample, output)
        assert list(output.iterdir()) == []


def test_violation_plot():
    """Save the plot from calculated counts, not hardcoded data."""
    data = sample_data()
    counts = analyze_violation_types(filter_prior_inspections(data))
    with TemporaryDirectory() as folder:
        output = Path(folder)
        plot_violation_types(counts, output)
        assert (output / 'prior_red_types.png').stat().st_size > 0


def test_empty_violation_plot():
    """Skip plotting when no critical violations exist."""
    with TemporaryDirectory() as folder:
        output = Path(folder)
        plot_violation_types(pd.Series(dtype=int), output)
        assert list(output.iterdir()) == []


def test_eda_unique_observations():
    """Repeated violations must not inflate inspection or case counts."""
    data = sample_data()
    sample = data.iloc[:3].copy()
    sample['cases'] = 4
    sample['hospitalizations'] = 1
    sample['deaths'] = 0
    sample['Inspection Result'] = [
        'Unsatisfactory', 'Unsatisfactory', 'Satisfactory'
    ]
    with TemporaryDirectory() as folder:
        output = Path(folder)
        create_eda_outputs(sample, output)
        result = pd.read_csv(output / 'quantitative_summary.csv', index_col=0)
        assert result.loc['Violation Points', 'count'] == 3
        assert result.loc['Inspection Score', 'count'] == 2
        assert abs(result.loc['Inspection Score', 'mean'] - 7.5) < 1e-07
        assert result.loc['cases', 'count'] == 1
        assert result.loc['cases', 'mean'] == 4
        missing = pd.read_csv(output / 'missing_data_summary.csv', index_col=0)
        assert missing.loc['Violation Type', 'Missing Count'] == 1
        assert abs(
            missing.loc['Violation Type', 'Missing Percentage (%)'] - 100 / 3
        ) < 1e-07
        for name in [
            'violation_type_distribution.png',
            'inspection_result_distribution.png',
            'outbreak_cases_distribution.png',
        ]:
            assert (output / name).stat().st_size > 0


if __name__ == '__main__':
    test_date_range()
    test_prior_filter()
    test_inspection_summary()
    test_restaurant_summary()
    test_violation_counts()
    test_unknown_classification()
    test_filter_boundaries()
    test_blue_only()
    test_separate_outbreak_events()
    test_county_comparison()
    test_county_comparison_unknown_only()
    test_violation_plot()
    test_empty_violation_plot()
    test_eda_unique_observations()
    print('All 14 tests passed!')
