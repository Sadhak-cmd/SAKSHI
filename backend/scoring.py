import json
from datetime import date, timedelta

import pandas as pd

import config
from backend.db import get_statements


def item(name, status, reason):
    return {"item": name, "status": status, "reason": reason}


def _statement_item(name, statements, role):
    """Count only intact statements whose role matches this checklist row."""
    count = len([s for s in statements if s["intact"] and s["role"] == role])
    if count:
        return item(name, "present", f"{count} signed and unchanged")
    return item(name, "missing", "None collected yet")


def checklist(pid, data):
    """What the officer can and cannot rely on for one parcel. No scores."""
    with open(f"{data}/event.json") as f:
        flood = date.fromisoformat(json.load(f)["flood_date"])
    stats = pd.read_csv(f"{data}/flood_stats.csv").set_index("pid").loc[pid]
    ndvi = pd.read_csv(f"{data}/ndvi_timeseries.csv", parse_dates=["date"])

    start, end = (pd.Timestamp(flood + timedelta(days=d)) for d in config.PRE_WINDOW_DAYS)
    before = ndvi[(ndvi.pid == pid) & ndvi.date.between(start, end)].ndvi

    items = []
    if before.empty:
        items.append(item("Crop before flood", "missing", "No clear satellite image"))
    elif before.median() >= config.PRESENT_NDVI:
        items.append(item("Crop before flood", "present", "Field was green"))
    else:
        items.append(item("Crop before flood", "missing", "Field was not clearly green"))

    if stats.flooded_fraction >= config.FLOOD_FRAC:
        items.append(item("Flood on field", "present", "Radar shows water"))
    else:
        items.append(item("Flood on field", "missing", "Radar did not confirm it"))

    if stats.pure_pixels >= config.MIN_PURE_PIXELS:
        items.append(item("Field size", "present", "Enough pixels to measure"))
    else:
        items.append(item("Field size", "uncertain", "Too few pixels to measure"))

    statements = get_statements(pid)
    items.append(_statement_item("Neighbour statement", statements, "Neighbour"))
    items.append(_statement_item("Official statement", statements, "Village official"))

    return items


# Cheapest first. The order is our own rough judgement of effort.
NEXT_STEPS = [
    ("Neighbour statement", "Ask a neighbour for a statement"),
    ("Official statement", "Ask a village official for a statement"),
    ("Flood on field", "Ask for a dated photo of the flooded field"),
    ("Crop before flood", "Ask for seed or fertiliser receipts"),
    ("Field size", "Send someone to measure and check the field"),
]


def next_evidence(pid, data):
    """Gaps in the checklist, with the easiest one to fill first."""
    gaps = {i["item"] for i in checklist(pid, data) if i["status"] != "present"}
    return [{"gap": name, "action": action} for name, action in NEXT_STEPS if name in gaps]