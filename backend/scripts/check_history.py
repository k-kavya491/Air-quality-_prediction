from db.influx_client import client

query = '''
from(bucket: "aqi_readings")
  |> range(start: -7d)
  |> filter(fn: (r) => r._measurement == "aqi_readings")
  |> filter(fn: (r) => r._field == "aqi")
  |> keep(columns: ["_time", "_value", "station_id"])
  |> sort(columns: ["_time"])
'''

tables = client.query_api().query(query)

rows = [
    (record.get_time(), record.values.get("station_id"), record.get_value())
    for table in tables
    for record in table.records
]

print("AQI readings found:", len(rows))

for row in rows:
    print(row)
