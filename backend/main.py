import json
from fastapi import FastAPI

app = FastAPI()
DATA = "data_fixture"  # change to "data" once real data is ready

# Fake answers until the real damage test is ready
STUB = {"P1": "supports_flood_loss", "P2": "seasonal_pattern", "P3": "low_confidence"}

@app.get("/parcels")
def parcels():
    with open(f"{DATA}/parcels.geojson") as f:
        features = json.load(f)["features"]
    return [
        {**p["properties"], "signal": STUB[p["properties"]["id"]]}
        for p in features
        if p["properties"]["role"] == "claim"
    ]
from backend.scoring import checklist

@app.get("/parcels/{pid}/checklist")
def parcel_checklist(pid: str):
    return checklist(pid, DATA)
from backend.scoring import next_evidence

@app.get("/parcels/{pid}/next")
def parcel_next(pid: str):
    return next_evidence(pid, DATA)
from fastapi.responses import FileResponse

@app.get("/")
def home():
    return FileResponse("frontend/index.html")

from pydantic import BaseModel

from backend.db import add_statement, get_statements


class Statement(BaseModel):
    name: str
    role: str
    text: str


@app.get("/parcels/{pid}/statements")
def list_statements(pid: str):
    return get_statements(pid)


@app.post("/parcels/{pid}/statements")
def new_statement(pid: str, s: Statement):
    add_statement(pid, f"{s.name} (SYNTHETIC)", s.role, s.text)
    return {"saved": True}

import pandas as pd
from fastapi.staticfiles import StaticFiles

app.mount("/images", StaticFiles(directory=f"{DATA}/images"), name="images")


@app.get("/parcels/{pid}/ndvi")
def parcel_ndvi(pid: str):
    with open(f"{DATA}/event.json") as f:
        flood = json.load(f)["flood_date"]
    df = pd.read_csv(f"{DATA}/ndvi_timeseries.csv")
    rows = df[(df.pid == pid) & df.date.str.startswith(flood[:4])]
    return {"flood_date": flood, "points": rows[["date", "ndvi"]].to_dict("records")}

@app.get("/fields")
def fields():
    with open(f"{DATA}/parcels.geojson") as f:
        return json.load(f)