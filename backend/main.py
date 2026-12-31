import json
import os
from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.analysis_stub import analyse_parcel
from backend.db import add_statement, get_statements
from backend.scoring import checklist, next_evidence

app = FastAPI()
DATA = os.environ.get("SAKSHI_DATA", "data_fixture")


def load_parcels():
    with open(f"{DATA}/parcels.geojson") as f:
        return json.load(f)["features"]


def require_claim_parcel(pid: str):
    """Only claim parcels may be queried or attested; others return 404."""
    claim_ids = {
        p["properties"]["id"]
        for p in load_parcels()
        if p["properties"]["role"] == "claim"
    }
    if pid not in claim_ids:
        raise HTTPException(status_code=404, detail="Unknown claim parcel")


@app.get("/parcels")
def parcels():
    return [
        {
            **p["properties"],
            "signal": analyse_parcel(p["properties"]["id"], DATA)["signal"],
        }
        for p in load_parcels()
        if p["properties"]["role"] == "claim"
    ]


@app.get("/parcels/{pid}/checklist")
def parcel_checklist(pid: str):
    require_claim_parcel(pid)
    return checklist(pid, DATA)


@app.get("/parcels/{pid}/next")
def parcel_next(pid: str):
    require_claim_parcel(pid)
    return next_evidence(pid, DATA)


@app.get("/")
def home():
    return FileResponse("frontend/index.html")


class Statement(BaseModel):
    name: str
    role: Literal["Neighbour", "Village official"]
    text: str


@app.get("/parcels/{pid}/statements")
def list_statements(pid: str):
    require_claim_parcel(pid)
    return get_statements(pid)


@app.post("/parcels/{pid}/statements")
def new_statement(pid: str, s: Statement):
    require_claim_parcel(pid)
    add_statement(pid, f"{s.name} (SYNTHETIC)", s.role, s.text)
    return {"saved": True}


app.mount("/images", StaticFiles(directory=f"{DATA}/images"), name="images")


@app.get("/parcels/{pid}/ndvi")
def parcel_ndvi(pid: str):
    require_claim_parcel(pid)
    with open(f"{DATA}/event.json") as f:
        flood = json.load(f)["flood_date"]
    df = pd.read_csv(f"{DATA}/ndvi_timeseries.csv")
    rows = df[(df.pid == pid) & df.date.str.startswith(flood[:4])]
    return {"flood_date": flood, "points": rows[["date", "ndvi"]].to_dict("records")}


@app.get("/fields")
def fields():
    with open(f"{DATA}/parcels.geojson") as f:
        return json.load(f)
