import matplotlib.pyplot as plt
import pandas as pd
df = pd.read_csv("data_fixture/ndvi_timeseries.csv", parse_dates=["date"])
for y in sorted(df.date.dt.year.unique()):
    s = df[(df.pid == "P1") & (df.date.dt.year == y)]
    plt.plot(s.date.dt.dayofyear, s.ndvi, marker=".", label=str(y))
plt.legend(); plt.xlabel("day of year"); plt.ylabel("NDVI"); plt.show()


var d = '2025-09-10';   // a date that appears in your CSV
var img = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(aoi).filterDate(d, ee.Date(d).advance(3, 'day')).mosaic();
Map.addLayer(img.normalizedDifference(['B8', 'B4']),
  {min: 0, max: 0.9, palette: ['brown', 'yellow', 'green']}, 'NDVI ' + d);