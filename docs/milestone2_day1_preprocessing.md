\# AirSense — Milestone 2, Day 1

\## Dataset Analysis and Preprocessing Report



\### 1. Objective



Prepare historical environmental data for future AQI forecasting using LSTM and GRU models.



\### 2. Dataset Overview



\- \*\*Database:\*\* InfluxDB

\- \*\*Bucket:\*\* `aqi\_readings`

\- \*\*Measurement:\*\* `environmental\_readings`

\- \*\*Total records:\*\* 115

\- \*\*Unique location keys:\*\* 8, representing approximately 7 cities

\- \*\*Historical period:\*\* November 12–14, 2026

\- \*\*Timestamp format:\*\* UTC

\- \*\*Sampling frequency:\*\* Irregular



The dataset contains air quality, pollutant, weather and traffic measurements.



\### 3. Data Quality Analysis



The following checks were performed:



\- Negative pollutant and AQI measurements

\- Invalid humidity values

\- Invalid geographical coordinates

\- Invalid timestamps

\- Duplicate location/timestamp records

\- Missing environmental measurements



\*\*Results:\*\*



\- No invalid timestamps or coordinates detected

\- No duplicate location/timestamp records detected

\- No negative AQI or pollutant measurements detected

\- Five records have missing traffic measurements



\### 4. Data Cleaning



The cleaning process:



1\. Removed unnecessary InfluxDB metadata columns.

2\. Converted timestamps into UTC datetime values.

3\. Checked invalid and missing measurements.

4\. Removed duplicate location/timestamp records.

5\. Sorted observations by location and time.

6\. Preserved missing traffic values and added a missing-data indicator.



\*\*Cleaned records:\*\* 115



\*\*Output:\*\* `backend/data/environment\_cleaned.csv`



\### 5. Exploratory Data Analysis



Historical AQI statistics:



| Metric | Value |

|---|---:|

| Minimum AQI | 19 |

| Maximum AQI | 267 |

| Mean AQI | 146.41 |

| Median AQI | 150 |

| Standard deviation | 51.60 |



Delhi had the highest average AQI among the observed locations, while Bengaluru had the lowest.



\### 6. Correlation Analysis



Selected overall Pearson correlations with AQI:



| Feature | Correlation |

|---|---:|

| PM2.5 | +0.847 |

| PM10 | +0.771 |

| Traffic speed | +0.738 |

| NO2 | +0.545 |

| Humidity | +0.370 |

| Wind speed | -0.309 |



These relationships are exploratory. Correlation does not establish causation, and results may be affected by differences between cities and the limited sample size.



\### 7. Data Visualization



Generated visualizations:



\- `average\_aqi\_by\_city.png`

\- `aqi\_trends.png`

\- `aqi\_correlations.png`



\*\*Directory:\*\* `backend/data/graphs/`



\### 8. Time-Series Preparation



Observations were arranged chronologically by location.



Time intervals between consecutive observations were calculated to identify irregular sampling and long gaps.



\*\*Output:\*\* `backend/data/timeseries/environment\_timeseries.csv`



No synthetic hourly observations were generated.



\### 9. Feature Selection



Twelve historical input features were selected:



1\. AQI

2\. PM2.5

3\. PM10

4\. NO2

5\. O3

6\. CO

7\. Temperature

8\. Humidity

9\. Wind speed

10\. Current traffic speed

11\. Free-flow traffic speed

12\. Missing-traffic indicator



\*\*Future prediction target:\*\* AQI at a specified future timestamp.



\*\*Output:\*\* `backend/data/timeseries/selected\_features.csv`



\### 10. Normalization and Dataset Splitting



The 115 observations were sorted chronologically and divided into preliminary datasets.



| Dataset | Records |

|---|---:|

| Training | 80 |

| Validation | 17 |

| Testing | 18 |



Preprocessing techniques:



\- Median imputation fitted using training observations only

\- MinMax normalization fitted using training observations only

\- Saved imputer, scaler and feature definitions



\*\*Directory:\*\* `backend/data/ml/`



These splits are preliminary and do not yet contain timestamp-aligned future AQI targets.



\### 11. Forecasting Requirements



\*\*Forecast horizons:\*\*



\- 1 hour

\- 3 hours

\- 6 hours

\- 24 hours



\*\*Proposed lookback window:\*\* 24 hours



\*\*Intended sampling frequency:\*\* Hourly



\*\*Target alignment:\*\* Timestamp-based



\*\*Configuration:\*\* `backend/forecast\_config.py`



\### 12. Current Limitations and Next Steps



The current dataset contains only 115 irregular observations covering approximately 50 hours overall.



This is insufficient for reliable LSTM/GRU forecasting, particularly for 24-hour predictions.



Planned improvements:



1\. Collect additional genuine historical AQI data.

2\. Configure reliable automatic hourly environmental data collection.

3\. Aim for at least 90 days of hourly observations per city for initial experiments.

4\. Examine outliers, measurement units and location consistency.

5\. Prepare continuous sequences without crossing large missing-data gaps.

6\. Construct timestamp-aligned future AQI labels.

7\. Rebuild chronological training, validation and test datasets for forecasting.

8\. Train and evaluate LSTM and GRU models once sufficient data is available.



\### 13. Conclusion



Milestone 2 Day 1 established the initial dataset cleaning, exploratory analysis, visualization, feature selection, normalization and forecasting configuration pipeline.



The preprocessing foundation is ready for further development. Reliable forecasting model training remains dependent on obtaining sufficient historical observations and preparing valid time-series sequences.



