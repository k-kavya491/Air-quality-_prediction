# AirSense — Milestone 2 Day 1 Final Analysis

## Scope
Analysis of existing processed historical datasets. This report does not claim unavailable data were collected.

## Data inventory
- visakhapatnam: 719 rows; available columns: timestamp, pm25, pm10, no2, o3, co, temperature_c, humidity_percent, pressure_hpa, wind_speed_kmh, precipitation_mm, aqi_extended_estimate, aqi_training_eligible, aqi_long_gap_flag
- hyderabad: 720 rows; available columns: timestamp, pm25, pm10, no2, o3, co, temperature_c, humidity_percent, pressure_hpa, wind_speed_kmh, precipitation_mm, aqi_extended_estimate, aqi_training_eligible, aqi_long_gap_flag
- delhi: 720 rows; available columns: timestamp, pm25, pm10, no2, o3, co, temperature_c, humidity_percent, pressure_hpa, wind_speed_kmh, precipitation_mm, aqi_extended_estimate, aqi_training_eligible, aqi_long_gap_flag
- mumbai: 719 rows; available columns: timestamp, pm25, pm10, no2, o3, co, temperature_c, humidity_percent, pressure_hpa, wind_speed_kmh, precipitation_mm, aqi_extended_estimate, aqi_training_eligible, aqi_long_gap_flag
- chennai: 729 rows; available columns: timestamp, pm25, pm10, no2, o3, co, temperature_c, humidity_percent, pressure_hpa, wind_speed_kmh, precipitation_mm, aqi_extended_estimate, aqi_training_eligible, aqi_long_gap_flag
- bengaluru: 730 rows; available columns: timestamp, pm25, pm10, no2, o3, co, temperature_c, humidity_percent, pressure_hpa, wind_speed_kmh, precipitation_mm, aqi_extended_estimate, aqi_training_eligible, aqi_long_gap_flag
- kolkata: 719 rows; available columns: timestamp, pm25, pm10, no2, o3, co, temperature_c, humidity_percent, pressure_hpa, wind_speed_kmh, precipitation_mm, aqi_extended_estimate, aqi_training_eligible, aqi_long_gap_flag

## AQI correlations
Pearson correlation computed using complete numeric AQI-feature pairs separately for each city. Correlation is descriptive, not evidence of causation. Empty results mean insufficient pairs or zero variance. Because the AQI estimate may be derived from pollutant values, pollutant correlations are not independent evidence of predictive power.

| City | Feature | Valid pairs | Pearson r |
|---|---|---:|---:|
| visakhapatnam | pm25 | 311 | 0.654053 |
| visakhapatnam | pm10 | 303 | 0.766490 |
| visakhapatnam | no2 | 299 | 0.351687 |
| visakhapatnam | o3 | 281 | 0.497957 |
| visakhapatnam | co | 287 | 0.183080 |
| visakhapatnam | temperature_c | 336 | 0.063323 |
| visakhapatnam | humidity_percent | 336 | -0.372523 |
| visakhapatnam | pressure_hpa | 336 | -0.125525 |
| visakhapatnam | wind_speed_kmh | 336 | 0.059168 |
| visakhapatnam | precipitation_mm | 336 | -0.152216 |
| hyderabad | pm25 | 466 | 0.692261 |
| hyderabad | pm10 | 467 | 0.726330 |
| hyderabad | no2 | 448 | 0.742336 |
| hyderabad | o3 | 451 | 0.615912 |
| hyderabad | co | 450 | -0.379906 |
| hyderabad | temperature_c | 493 | -0.029078 |
| hyderabad | humidity_percent | 493 | -0.573101 |
| hyderabad | pressure_hpa | 493 | 0.406410 |
| hyderabad | wind_speed_kmh | 493 | -0.080765 |
| hyderabad | precipitation_mm | 493 | -0.174272 |
| delhi | pm25 | 413 | 0.625989 |
| delhi | pm10 | 409 | 0.636515 |
| delhi | no2 | 412 | 0.027899 |
| delhi | o3 | 411 | 0.188982 |
| delhi | co | 401 | 0.105331 |
| delhi | temperature_c | 441 | 0.235536 |
| delhi | humidity_percent | 441 | -0.049658 |
| delhi | pressure_hpa | 441 | -0.196405 |
| delhi | wind_speed_kmh | 441 | -0.050181 |
| delhi | precipitation_mm | 441 | -0.117311 |
| mumbai | pm25 | 486 | 0.586334 |
| mumbai | pm10 | 486 | 0.642583 |
| mumbai | no2 | 488 | 0.302798 |
| mumbai | o3 | 161 | -0.136603 |
| mumbai | co | 164 | 0.121678 |
| mumbai | temperature_c | 513 | 0.092252 |
| mumbai | humidity_percent | 513 | -0.342619 |
| mumbai | pressure_hpa | 513 | 0.111362 |
| mumbai | wind_speed_kmh | 513 | 0.103918 |
| mumbai | precipitation_mm | 513 | -0.098799 |
| chennai | pm25 | 360 | 0.790918 |
| chennai | pm10 | 361 | 0.634043 |
| chennai | no2 | 380 | 0.854401 |
| chennai | o3 | 382 | 0.639066 |
| chennai | co | 382 | 0.525195 |
| chennai | temperature_c | 404 | 0.210982 |
| chennai | humidity_percent | 404 | -0.472914 |
| chennai | pressure_hpa | 404 | 0.111884 |
| chennai | wind_speed_kmh | 404 | 0.525934 |
| chennai | precipitation_mm | 404 | -0.285648 |
| bengaluru | pm25 | 523 | 0.713224 |
| bengaluru | pm10 | 473 | 0.599148 |
| bengaluru | no2 | 524 | 0.507787 |
| bengaluru | o3 | 524 | 0.685460 |
| bengaluru | co | 471 | 0.160829 |
| bengaluru | temperature_c | 553 | -0.047195 |
| bengaluru | humidity_percent | 553 | -0.228077 |
| bengaluru | pressure_hpa | 553 | 0.288048 |
| bengaluru | wind_speed_kmh | 553 | 0.056796 |
| bengaluru | precipitation_mm | 553 | -0.088462 |
| kolkata | pm25 | 513 | 0.665617 |
| kolkata | pm10 | 513 | 0.665507 |
| kolkata | no2 | 510 | 0.143785 |
| kolkata | o3 | 514 | 0.089500 |
| kolkata | co | 514 | 0.211391 |
| kolkata | temperature_c | 538 | -0.121983 |
| kolkata | humidity_percent | 538 | -0.296274 |
| kolkata | pressure_hpa | 538 | -0.048470 |
| kolkata | wind_speed_kmh | 538 | 0.148997 |
| kolkata | precipitation_mm | 538 | -0.229291 |

## Data limitations
- Historical traffic features are not present in the six-feature ML training dataset. Do not claim traffic–AQI correlations or traffic-aware model training.
- Historical CO units/consistency were not verified for use in AQI estimation; do not claim CO was included in AQI targets.
- The model uses provisional estimated AQI, not independently validated ground-truth AQI.
- Missing values and gaps reduce eligible sequences; Chennai has no eligible test sequences in the recorded evaluation.

## Time series preparation
Existing preprocessing builds 24-hour windows, forecasts 1/3/6/24 hours, splits chronologically with an embargo, and fits input normalization on training data only.

## Output
Correlation data: `backend/data/evaluation/day1_correlations.csv`.
