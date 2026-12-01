\# AirSense — Day 1 Dataset Analysis and Preprocessing Report



\## 1. Objective

To analyze and preprocess historical environmental data for AQI forecasting using LSTM and GRU models.



\## 2. Dataset

Historical environmental data was collected for seven Indian cities: Visakhapatnam, Hyderabad, Delhi, Mumbai, Chennai, Bengaluru and Kolkata.



\- Total historical records: 5,056

\- Quality-eligible AQI records: 3,278

\- Data frequency: Hourly

\- Data sources: OpenAQ for pollutants and Open-Meteo for historical weather

\- Historical traffic: Not available



\## 3. Data Cleaning

The processed datasets were checked for missing values, duplicate timestamps, invalid timestamps and negative measurements.



Results:

\- Duplicate timestamps: 0

\- Invalid timestamps: 0

\- Negative measurements in checked fields: 0

\- Weather measurements: No missing values

\- Pollutant measurements: Missing values exist and were retained as missing rather than replaced with invented readings



Provisional AQI estimates were quality-filtered before machine learning dataset preparation.



\## 4. Exploratory Data Analysis

AQI trend graphs, descriptive statistics and correlation heatmaps were generated for all seven cities.



Delhi had the highest average provisional AQI in the collected dataset, approximately 329.32, while Bengaluru had the lowest, approximately 74.99.



PM2.5 and PM10 showed positive correlations with provisional AQI across all seven cities. Humidity showed negative correlations in all seven cities. These correlations do not establish causation.



Generated outputs are stored in `backend/data/eda/`.



\## 5. Machine Learning Features

Six features were selected for the initial forecasting model:



1\. Historical provisional AQI

2\. Temperature

3\. Humidity

4\. Atmospheric pressure

5\. Wind speed

6\. Precipitation



Historical pollutant concentrations and traffic were not included as separate model inputs in this initial six-feature dataset.



\## 6. Prediction Requirements

The forecasting model will predict AQI at four horizons:



\- 1 hour ahead

\- 3 hours ahead

\- 6 hours ahead

\- 24 hours ahead



Each input sequence contains 24 hours of historical environmental measurements.



\## 7. Training Dataset Preparation

Chronological training, validation and testing splits were prepared with separation gaps.



\- Training: 916 sequences

\- Validation: 67 sequences

\- Testing: 71 sequences



Input features were normalized using statistics calculated from training data only.



The preprocessing configuration was saved for future model training and inference.



\## 8. Limitations

\- Historical traffic data is not available for the initial model.

\- Some historical pollutant readings are missing.

\- AQI estimates are provisional and require further methodology validation.

\- Carbon monoxide measurement units require verification.

\- Validation and testing sequences are limited for some cities.

\- The dataset supports initial experimental model development, not yet validated operational forecasting.



\## 9. Conclusion

Historical AQI and weather data have been analyzed, quality-filtered and transformed into chronological machine learning datasets. The initial dataset is ready for experimental LSTM and GRU model training, subject to the documented limitations.

