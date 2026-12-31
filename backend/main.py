import json
import os
from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.analysis_stub import analyse_parcel
from backend.db import (
    add_statement,
    create_claim,
    get_attestations,
    get_claim,
    get_packets,
    get_statements,
    list_claims,
)
from backend.packet import create_packet, make_pdf, tamper_packet, verify_packet
from backend.scoring import (
    build_analysis_context,
    checklist,
    evaluate_checklist,
    next_evidence,
    plan_gaps,
)

app = FastAPI()
DATA = os.environ.get("SAKSHI_DATA", "data_fixture")


def load_geojson():
    with open(f"{DATA}/parcels.geojson") as f:
        return json.load(f)


def load_parcels():
    return load_geojson()["features"]


def get_claim_parcel(pid: str):
    """Return the GeoJSON feature for a claim parcel, or raise 404."""
    for feature in load_parcels():
        props = feature["properties"]
        if props["id"] == pid and props["role"] == "claim":
            return feature
    raise HTTPException(status_code=404, detail="Unknown claim parcel")


def require_claim_parcel(pid: str):
    """Only claim parcels may be queried or attested; others return 404."""
    get_claim_parcel(pid)


class ClaimCreate(BaseModel):
    parcel_id: str


@app.post("/api/claims")
def api_create_claim(body: ClaimCreate):
    feature = get_claim_parcel(body.parcel_id)
    return create_claim(body.parcel_id, feature["properties"]["label"])


@app.get("/api/claims")
def api_list_claims():
    return list_claims()


@app.get("/api/claims/{claim_id}")
def api_get_claim(claim_id: str):
    claim = get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    parcel = get_claim_parcel(claim["parcel_id"])
    with open(f"{DATA}/event.json") as f:
        event = json.load(f)
    analysis = build_analysis_context(claim["parcel_id"], DATA)
    attestations = get_attestations(claim_id)
    checklist_result = evaluate_checklist(analysis, attestations, claim)
    gap_planner = plan_gaps(checklist_result)
    packets = get_packets(claim_id)
    return {
        "claim": claim,
        "parcel": parcel,
        "event": event,
        "analysis": analysis,
        "attestations": attestations,
        "checklist": checklist_result,
        "gap_planner": gap_planner,
        "packets": packets,
    }


@app.post("/api/claims/{claim_id}/packet")
def api_create_packet(claim_id: str):
    claim = get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    parcel = get_claim_parcel(claim["parcel_id"])
    with open(f"{DATA}/event.json") as f:
        event = json.load(f)
    analysis = build_analysis_context(claim["parcel_id"], DATA)
    attestations = get_attestations(claim_id)
    checklist_result = evaluate_checklist(analysis, attestations, claim)
    return create_packet(claim, parcel, event, analysis, attestations, checklist_result, DATA)


@app.get("/api/verify/{claim_id}/{version}")
def api_verify_packet(claim_id: str, version: int):
    result = verify_packet(claim_id, version)
    if not result:
        raise HTTPException(status_code=404, detail="Packet not found")
    return result


@app.post("/api/dev/tamper/{claim_id}")
def api_dev_tamper(claim_id: str, version: int = 1):
    result = tamper_packet(claim_id, version)
    if not result:
        raise HTTPException(status_code=404, detail="Packet not found")
    return result


@app.get("/api/claims/{claim_id}/packet.pdf")
def api_packet_pdf(claim_id: str, version: int | None = None):
    try:
        pdf_bytes = make_pdf(claim_id, version)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    ver_label = version if version is not None else "latest"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{claim_id}-v{ver_label}.pdf"'},
    )


@app.get("/api/map")
def api_map():
    geojson = load_geojson()
    for feature in geojson["features"]:
        props = feature["properties"]
        if props["role"] == "claim":
            props["signal"] = analyse_parcel(props["id"], DATA)["signal"]
    with open(f"{DATA}/event.json") as f:
        event = json.load(f)
    return {
        "parcels": geojson,
        "bounds": event["bounds"],
        "images": {
            "before": "/data-images/before.png",
            "after": "/data-images/after.png",
            "flood": "/data-images/flood.png",
        },
    }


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
    return load_geojson()


app.mount("/images", StaticFiles(directory=f"{DATA}/images"), name="images")
app.mount("/data-images", StaticFiles(directory=f"{DATA}/images"), name="data-images")
# Mount frontend last so it never shadows API routes.
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
