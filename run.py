import pandas as pd
df = pd.read_csv("data_fixture/ndvi_timeseries.csv", parse_dates=["date"])
for pid in ["P1", "C1"]:
    s = df[(df.pid == pid) & (df.date >= "2025-09-10") & (df.date <= "2025-10-31")]
    print(pid); print(s[["date", "ndvi"]].round(2).to_string(index=False))