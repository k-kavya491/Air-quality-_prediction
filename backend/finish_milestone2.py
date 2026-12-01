"""Finalize AirSense Milestone 2 analysis without modifying existing models/data."""
from pathlib import Path
import csv
import math
import statistics

ROOT = Path(__file__).resolve().parent
PROCESSED = ROOT / 'data' / 'processed'
EVAL = ROOT / 'data' / 'evaluation'
DOCS = ROOT.parent / 'docs'
CITIES = ['visakhapatnam','hyderabad','delhi','mumbai','chennai','bengaluru','kolkata']
TARGET = 'aqi_extended_estimate'
CANDIDATES = ['pm25','pm10','no2','o3','co','temperature_c','humidity_percent','pressure_hpa','wind_speed_kmh','precipitation_mm']
HORIZONS = [1,3,6,24]

def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None

def pearson(pairs):
    if len(pairs) < 3:
        return None
    xs, ys = zip(*pairs)
    mx, my = statistics.mean(xs), statistics.mean(ys)
    vx = sum((x-mx)**2 for x in xs)
    vy = sum((y-my)**2 for y in ys)
    if vx <= 0 or vy <= 0:
        return None
    return sum((x-mx)*(y-my) for x,y in pairs) / math.sqrt(vx*vy)

def read_csv(path):
    with path.open('r',encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def write_csv(path, rows, fields):
    with path.open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

def main():
    EVAL.mkdir(parents=True,exist_ok=True)
    DOCS.mkdir(parents=True,exist_ok=True)
    corr_rows=[]
    data_notes=[]
    for city in CITIES:
        path=PROCESSED / f'{city}_model_dataset.csv'
        if not path.exists():
            print(f'WARNING: missing dataset: {path}')
            data_notes.append(f'- {city}: processed dataset missing; not analyzed')
            continue
        records=read_csv(path)
        if not records:
            data_notes.append(f'- {city}: dataset empty')
            continue
        columns=list(records[0].keys())
        data_notes.append(f'- {city}: {len(records)} rows; available columns: {", ".join(columns)}')
        if TARGET not in columns:
            print(f'WARNING: {city} missing {TARGET}')
            continue
        for feature in CANDIDATES:
            if feature not in columns:
                continue
            pairs=[]
            for r in records:
                x=number(r.get(feature)); y=number(r.get(TARGET))
                if x is not None and y is not None:
                    pairs.append((x,y))
            value=pearson(pairs)
            corr_rows.append({'city':city,'feature':feature,'valid_pairs':len(pairs),
                              'pearson_r': '' if value is None else f'{value:.6f}'})
        print(f'{city}: {len(records)} rows, {sum(r["city"]==city for r in corr_rows)} correlations')
    corr_path=EVAL / 'day1_correlations.csv'
    write_csv(corr_path,corr_rows,['city','feature','valid_pairs','pearson_r'])
    if not corr_rows:
        print('WARNING: No correlations calculated. Check processed CSV paths/columns.')
    corr_md='\n'.join(f'| {r["city"]} | {r["feature"]} | {r["valid_pairs"]} | {r["pearson_r"] or "N/A"} |' for r in corr_rows)
    day1=f'''# AirSense — Milestone 2 Day 1 Final Analysis\n\n## Scope\nAnalysis of existing processed historical datasets. This report does not claim unavailable data were collected.\n\n## Data inventory\n{chr(10).join(data_notes) or 'No processed datasets found.'}\n\n## AQI correlations\nPearson correlation computed using complete numeric AQI-feature pairs separately for each city. Correlation is descriptive, not evidence of causation. Empty results mean insufficient pairs or zero variance. Because the AQI estimate may be derived from pollutant values, pollutant correlations are not independent evidence of predictive power.\n\n| City | Feature | Valid pairs | Pearson r |\n|---|---|---:|---:|\n{corr_md}\n\n## Data limitations\n- Historical traffic features are not present in the six-feature ML training dataset. Do not claim traffic–AQI correlations or traffic-aware model training.\n- Historical CO units/consistency were not verified for use in AQI estimation; do not claim CO was included in AQI targets.\n- The model uses provisional estimated AQI, not independently validated ground-truth AQI.\n- Missing values and gaps reduce eligible sequences; Chennai has no eligible test sequences in the recorded evaluation.\n\n## Time series preparation\nExisting preprocessing builds 24-hour windows, forecasts 1/3/6/24 hours, splits chronologically with an embargo, and fits input normalization on training data only.\n\n## Output\nCorrelation data: `backend/data/evaluation/day1_correlations.csv`.\n'''
    day1_path=DOCS/'milestone2_day1_final_analysis.md'
    day1_path.write_text(day1,encoding='utf-8')

    metrics_path=EVAL/'city_model_metrics.csv'
    metrics=[]
    if metrics_path.exists():
        metrics=read_csv(metrics_path)
    else:
        print(f'WARNING: missing city metrics: {metrics_path}')
    summary=[]
    for city in CITIES:
        matches=[r for r in metrics if r.get('city','').strip().lower()==city and str(r.get('horizon_hours','')).strip()=='1']
        if not matches:
            summary.append(f'| {city} | Not evaluated | — | — |')
            continue
        best=min((r for r in matches if number(r.get('mae')) is not None),key=lambda r:float(r['mae']),default=None)
        if best:
            summary.append(f'| {city} | {best.get("model", "")} | {best.get("mae", "")} | {best.get("test_sequences", "")} |')
    day2=f'''# AirSense — Milestone 2 Day 2 Final Evaluation Addendum\n\n## Model evaluation\nExisting evaluation uses 71 historical test sequences. Values below are AQI-unit MAE from the previously recorded overall evaluation, not newly computed by this script.\n\n| Model | 1h MAE | 3h MAE | 6h MAE | 24h MAE |\n|---|---:|---:|---:|---:|\n| Original LSTM | 45.516 | 44.198 | 41.569 | 35.219 |\n| GRU | 18.026 | 17.742 | 17.988 | 38.178 |\n| Scaled LSTM | 28.228 | 31.002 | 28.373 | 39.604 |\n| Persistence | 1.877 | 4.550 | 8.570 | 34.012 |\n\nPersistence has the lowest aggregate MAE at all four horizons. Target scaling improved LSTM MAE at 1h, 3h, and 6h, but worsened 24h MAE. It did not outperform persistence.\n\n## City-wise 1-hour best MAE (from existing evaluation CSV)\n| City | Best model | MAE | Test sequences |\n|---|---|---:|---:|\n{chr(10).join(summary) if summary else '| No city metrics available | — | — | — |'}\n\n## Limitations and decision\n- Chennai has zero eligible test sequences; Bengaluru has only six. City-level results are exploratory and small-sample.\n- The six model input features include estimated AQI and weather, but not individual pollutant or historical traffic variables.\n- Forecasts use historical processed data and provisional estimated AQI; they are experimental, not validated live health forecasts.\n- Do not replace working models/API solely based on exploratory comparisons. Keep persistence as the short-term reference baseline.\n- Selecting models after repeated examination of the same test set can bias results; confirm future changes on new holdout data.\n\nSource: `backend/data/evaluation/city_model_metrics.csv` (when present).\n'''
    day2_path=DOCS/'milestone2_day2_final_addendum.md'
    day2_path.write_text(day2,encoding='utf-8')
    for path in (corr_path,day1_path,day2_path):
        print(f'CREATED: {path} ({path.stat().st_size} bytes)')

if __name__=='__main__':
    main()
