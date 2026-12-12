# king_county_food_safety_ratings

The following files contains the source code for result of the paper "FOOD: Food Observations, Opinions, and Disease". The paper explores the King County's Public Health Food Safety Dataset and how does the dataset.

## Preparation and Installation

The King County Dataset are locally loaded under folder '/sources'

The following dataset will automatically download via python files, thus a computer with access to internet is needed.
1. The Google Local Data (2021) (Accessed on: Oct 27th, 2026)
2. Foodborne illness outbreaks (Accessed on: Oct 27th, 2026)

## Open folders and run execute code by the following .py file order

### For RQ1: How have food safety inspection scores and violation rates changed across ZIP codes in King County between 2021 and 2025?

All python files and expected output are located in subfolder 'EDA_ProjectQuestion1_FoodSafetyRatings'

1. 'a_inspection_eda.py' to inspect the eda file
2. 'b_data_cleanup.py' to clean up the King County's file and execute the clean dataset
3. 'c_variable_visualization.py' to execute graphs for analysis
4. Optional: 'test_01_inspection_eda.py' and 'test_04_data_visualizations.py' to test the file

### For RQ2: Do restaurants in the same geographical region have better food safety inspection scores and also receive higher customer ratings?

All python files and expected output are located in subfolder 'EDA_ProjectQuestion2_FoodRatings'

1. 'a_GoogleMaps.py' to inspect, merged and compose data merged file
2. Optional: 'test_GoogleMaps.py' to test the function of the Google Maps file

### For RQ3: What patterns in the frequency, type, and severity of food safety violations are observed in restaurants within two years before reported foodborne illness outbreaks, and how do their inspection outcomes compare with overall King County inspections?

All python files and expected output are located in subfolder 'EDA_ProjectQuestion3_FoodbourneIllness'

1. 'a_outbreak_inspection.py' to inspect and compute output for the RQ question
2. 'b_outbreak_analysis.py' to execute the analysis for the research question
3. Optional 'test_outbreak_inspection.py' to test the function of the Outbreak file


Thank you, and have fun!