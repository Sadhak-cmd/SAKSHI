"""FastAPI backend for SAKSHI (SYNTHETIC flood-loss claim prototype)."""

import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend import db

REPO_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = REPO_ROOT / "frontend"

app = FastAPI(title="SAKSHI API (SYNTHETIC)")


@app.on_event("startup")
def _startup() -> None:
    db.init_db()


def _ensure_ready() -> None:
    # Also ensure schema exists when tests invoke app without lifespan startup.
    db.init_db()


class Respondent(BaseModel):
    name: str = Field(..., min_length=1)
    household_id: str = Field(..., min_length=1)
    relation: str = Field(..., min_length=1)


class AttestAnswers(BaseModel):
    cultivated_by_claimant: bool
    flooded: bool
    note: str = ""


class GeoInfo(BaseModel):
    lat: float
    lon: float
    accuracy_m: float
    captured_at: str


class AttestationPayload(BaseModel):
    respondent: Respondent
    answers: AttestAnswers
    geo: Optional[GeoInfo] = None
    device_id: str = Field(..., min_length=1)
    submitted_at: Optional[str] = None


@app.get("/api/claims")
def get_claims() -> List[Dict[str, Any]]:
    _ensure_ready()
    return db.list_claims()


@app.get("/api/claims/{claim_id}")
def get_claim(claim_id: str) -> Dict[str, Any]:
    _ensure_ready()
    claim = db.get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id!r} not found")
    attestations = db.list_attestations(claim_id)
    return {
        **claim,
        "synthetic_note": "All people, parcels, and attestations are SYNTHETIC.",
        "attestations": attestations,
    }


@app.post("/api/claims/{claim_id}/attest-links")
def create_attest_link(claim_id: str) -> Dict[str, Any]:
    _ensure_ready()
    claim = db.get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id!r} not found")
    link = db.create_attest_link(claim_id)
    return {
        **link,
        "url": f"/attest.html?token={link['token']}",
    }


@app.get("/api/attest-links/{token}")
def get_attest_link(token: str) -> Dict[str, Any]:
    _ensure_ready()
    link = db.get_attest_link(token)
    if not link:
        raise HTTPException(status_code=404, detail="Attestation link not found")
    claim = db.get_claim(link["claim_id"])
    return {
        **link,
        "claim": claim,
        "synthetic_note": "All names and parcels are SYNTHETIC.",
    }


@app.post("/api/attest/{token}")
def submit_attestation(token: str, body: AttestationPayload) -> Dict[str, Any]:
    _ensure_ready()
    link = db.get_attest_link(token)
    if not link:
        raise HTTPException(status_code=404, detail="Attestation link not found")
    if link["used_at"] is not None:
        raise HTTPException(status_code=409, detail="Attestation link already used")

    payload = body.model_dump()
    if not payload.get("submitted_at"):
        payload["submitted_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

    return db.add_attestation(link["claim_id"], token, payload)


@app.get("/attest.html")
def serve_attest_page() -> FileResponse:
    page = FRONTEND_DIR / "attest.html"
    if not page.is_file():
        raise HTTPException(status_code=404, detail="attest.html not found")
    return FileResponse(str(page))
