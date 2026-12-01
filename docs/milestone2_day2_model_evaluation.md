\# AirSense — Milestone 2, Day 2: AQI Forecasting Model Training and Evaluation



\## 1. Objective



Develop and evaluate LSTM and GRU deep learning models for predicting future Air Quality Index (AQI) values at 1-hour, 3-hour, 6-hour, and 24-hour horizons.



\## 2. Dataset Preparation



Historical air-quality and weather datasets were prepared for seven Indian cities: Visakhapatnam, Hyderabad, Delhi, Mumbai, Chennai, Bengaluru, and Kolkata.



The forecasting dataset contains six input features:



\- Estimated AQI

\- Temperature

\- Humidity

\- Atmospheric pressure

\- Wind speed

\- Precipitation



A 24-hour lookback window was used to predict four future AQI values.



The prepared sequence counts were:



| Dataset | Sequences |

|---|---:|

| Training | 916 |

| Validation | 67 |

| Testing | 71 |



Input features were standardized using training-data statistics. AQI targets remained on their original scale.



\## 3. Model Architectures



Two recurrent neural network architectures were implemented.



\*\*LSTM model:\*\*

\- LSTM layer with 64 units

\- Dropout of 0.2

\- LSTM layer with 32 units

\- Dropout of 0.2

\- Dense hidden layer with 32 units

\- Output layer with 4 neurons



\*\*GRU model:\*\*

\- GRU layer with 64 units

\- Dropout of 0.2

\- GRU layer with 32 units

\- Dropout of 0.2

\- Dense hidden layer with 32 units

\- Output layer with 4 neurons



Both models used the Adam optimizer, mean squared error loss, and early stopping.



\## 4. Training Results



| Model | Best validation MSE |

|---|---:|

| LSTM | 14,469.4492 |

| GRU | 264.8651 |



The GRU achieved its best validation result at epoch 46.



GRU showed substantially lower validation error than LSTM.



\## 5. Test Evaluation



Both models were evaluated on 71 test sequences. A persistence baseline was also evaluated, predicting that future AQI would equal the latest observed AQI.



\### Mean Absolute Error (MAE)



| Forecast horizon | LSTM | GRU | Persistence |

|---|---:|---:|---:|

| 1 hour | 45.516 | 18.026 | 1.877 |

| 3 hours | 44.198 | 17.742 | 4.550 |

| 6 hours | 41.569 | 17.988 | 8.570 |

| 24 hours | 35.219 | 38.178 | 34.012 |



\### Root Mean Squared Error (RMSE)



| Forecast horizon | LSTM | GRU | Persistence |

|---|---:|---:|---:|

| 1 hour | 55.600 | 35.742 | 3.424 |

| 3 hours | 54.582 | 37.972 | 6.957 |

| 6 hours | 51.505 | 41.434 | 12.945 |

| 24 hours | 44.711 | 61.328 | 53.046 |



\## 6. Prediction Visualization



Four comparison graphs were generated:



\- `prediction\_1h.png`

\- `prediction\_3h.png`

\- `prediction\_6h.png`

\- `prediction\_24h.png`



The graphs compare actual AQI values, LSTM predictions, GRU predictions, and persistence forecasts.



Graphs are stored in `backend/data/evaluation/plots/`.



The test sequence index is not a continuous chronological timeline across all cities.



\## 7. Findings



1\. GRU achieved substantially lower validation MSE than LSTM.

2\. GRU outperformed LSTM on 1-hour, 3-hour, and 6-hour test MAE and RMSE.

3\. Persistence achieved the lowest test MAE at all four horizons.

4\. LSTM achieved the lowest 24-hour test RMSE.

5\. Initial inspection suggested that the LSTM produced nearly constant predictions for some test samples.

6\. Neither neural network demonstrated consistent improvement over the persistence baseline.



\## 8. Limitations



\- Historical AQI values are provisional estimates, not independently verified official city-wide AQI measurements.

\- Historical traffic information was unavailable and was not included in model training.

\- The dataset covers a limited historical period.

\- Validation and test sequence counts are relatively small.

\- Some cities have limited representation in the validation or test sets.

\- Further evaluation is required before using neural-network predictions for operational alerts or recommendations.



\## 9. Conclusion



Both LSTM and GRU forecasting models were successfully developed, trained, saved, and evaluated.



GRU demonstrated stronger validation performance and better short-horizon results than LSTM. However, persistence forecasting performed better on test MAE at every horizon.



Therefore, neither neural network has yet been established as the preferred production forecasting model.



The next development stage is to improve forecasting reliability, generate predictions from new environmental inputs, and integrate an appropriately validated forecasting method into AirSense.


## 10. Pollutant-Enhanced LSTM and GRU Experiments

Two additional forecasting models were developed using historical
AQI estimates, weather measurements, and pollutant observations.

Input measurements:
- Estimated AQI
- Temperature
- Humidity
- Atmospheric pressure
- Wind speed
- Precipitation
- PM2.5
- PM10
- NO2
- O3

Four additional indicators identify missing pollutant observations.

Each input sequence contains 24 hourly observations and 14 channels.

Forecast horizons: 1, 3, 6, and 24 hours.

Training dataset:
- Training sequences: 916
- Validation sequences: 67
- Testing sequences: 71

Missing pollutant measurements were handled using forward filling
and fallback medians calculated from training periods only.

Traffic measurements were analyzed separately but excluded from
these models because historical coverage was insufficient.

CO was excluded pending verification of measurement units.

Both enhanced models were trained using standardized AQI targets.
The models and target scaler were saved separately from the
original forecasting models.

## 11. Enhanced Model Test Results

The following values represent mean absolute error (MAE)
in AQI units on the historical test dataset.

| Model | 1h | 3h | 6h | 24h |
|---|---:|---:|---:|---:|
| Persistence | 1.877 | 4.550 | 8.570 | 34.012 |
| Original LSTM | 45.516 | 44.198 | 41.569 | 35.219 |
| Original GRU | 18.026 | 17.742 | 17.988 | 38.178 |
| Scaled LSTM | 28.228 | 31.002 | 28.373 | 39.604 |
| Enhanced LSTM | 55.149 | 52.139 | 51.749 | 61.374 |
| Enhanced GRU | 29.963 | 36.870 | 31.104 | 45.411 |

The enhanced models did not outperform the persistence baseline
on any of the four forecast horizons.

The enhanced GRU performed better than the enhanced LSTM
on all four horizons according to MAE.

These findings indicate that adding pollutant features did not
improve generalization in the current experiment.

Potential contributing factors include missing observations,
limited historical coverage, differences between cities,
and distribution changes between training and testing periods.

These possible explanations have not been individually verified.

## 12. Traffic Correlation Analysis

Historical traffic observations were retrieved from InfluxDB.

The database contained 110 traffic-speed observations across
seven cities during November 12-14, 2026.

After matching traffic observations with estimated AQI by city
and hour, the following exploratory Pearson correlations
were obtained:

| City | Matched hours | Correlation |
|---|---:|---:|
| Visakhapatnam | 7 | 0.054 |
| Hyderabad | 4 | -0.060 |
| Delhi | 10 | -0.221 |
| Mumbai | 3 | 0.773 |
| Chennai | 1 | Insufficient data |
| Bengaluru | 5 | 0.120 |
| Kolkata | 2 | Insufficient data |

The samples were too small to establish reliable relationships.

Traffic features were therefore not incorporated into the
30-day historical model-training dataset.

## 13. Final Model Selection

Persistence forecasting achieved the lowest overall test MAE
at every evaluated horizon.

The original LSTM achieved a slightly lower 24-hour RMSE
than persistence, but did not outperform it on 24-hour MAE.

Persistence is selected as the current historical benchmark.

The original and enhanced LSTM/GRU models remain experimental.

The historical AQI targets are provisional estimates rather
than independently verified reference measurements.

Live forecasting accuracy has not yet been validated.

The existing forecasting API should not be presented as
a validated real-time prediction service until current-data
integration and prospective evaluation are completed.

## 14. Final Day 2 Conclusion

The following development activities have been completed:

- LSTM and GRU model implementation
- Historical time-series sequence preparation
- Chronological training, validation, and testing
- Four-horizon AQI forecasting experiments
- Pollutant-enhanced model development
- Training-only feature and target normalization
- MAE and RMSE evaluation
- City-wise performance analysis
- Persistence baseline comparison
- Experimental model selection
- Model and evaluation artifact storage

Remaining limitations include sparse historical traffic data,
estimated AQI targets, uneven city-level test coverage,
and the absence of validated live forecasting.

