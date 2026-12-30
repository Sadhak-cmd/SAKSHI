import pandas as pd
print(pd.read_csv("data/flood_stats.csv").round(2).to_string(index=False))