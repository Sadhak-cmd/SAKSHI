"""SQLite database helpers for SAKSHI claims and neighbour attestations."""

import datetime
import json
import os
import secrets
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = REPO_ROOT / "sakshi.db"


def get_db_path() -> Path:
    env_path = os.environ.get("SAKSHI_DB")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_data_dir() -> Path:
    env_dir = os.environ.get("SAKSHI_DATA_DIR")
    if env_dir:
        return Path(env_dir)
    real_dir = REPO_ROOT / "data"
    if (real_dir / "parcels.geojson").is_file() and (real_dir / "parcels.geojson").stat().st_size > 0:
        return real_dir
    return REPO_ROOT / "data_fixture"


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(get_db_path()))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables if missing and seed synthetic claim parcels when empty."""
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS claims (
                id TEXT PRIMARY KEY,
                parcel_id TEXT NOT NULL,
                claimant_label TEXT NOT NULL,
                crop TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS attest_links (
                token TEXT PRIMARY KEY,
                claim_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                used_at TEXT,
                FOREIGN KEY (claim_id) REFERENCES claims(id)
            );

            CREATE TABLE IF NOT EXISTS attestations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                claim_id TEXT NOT NULL,
                token TEXT,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (claim_id) REFERENCES claims(id)
            );
            """
        )
        _seed_claims_if_empty(conn)
        conn.commit()


def _seed_claims_if_empty(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
    if count > 0:
        return
    parcels_path = get_data_dir() / "parcels.geojson"
    if not parcels_path.is_file() or parcels_path.stat().st_size == 0:
        return
    parcels = json.loads(parcels_path.read_text(encoding="utf-8"))
    now = _utc_now()
    for feat in parcels.get("features", []):
        props = feat.get("properties", {})
        if props.get("role") != "claim":
            continue
        pid = props.get("id")
        if not pid:
            continue
        conn.execute(
            """
            INSERT OR IGNORE INTO claims (id, parcel_id, claimant_label, crop, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (pid, pid, props.get("label", f"{pid} (SYNTHETIC)"), props.get("crop"), now),
        )


def list_claims() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM claims ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def get_claim(claim_id: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
        return dict(row) if row else None


def create_attest_link(claim_id: str) -> Dict[str, Any]:
    token = secrets.token_urlsafe(16)
    created_at = _utc_now()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO attest_links (token, claim_id, created_at, used_at) VALUES (?, ?, ?, NULL)",
            (token, claim_id, created_at),
        )
        conn.commit()
    return {
        "token": token,
        "claim_id": claim_id,
        "created_at": created_at,
        "used_at": None,
    }


def get_attest_link(token: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM attest_links WHERE token = ?", (token,)).fetchone()
        return dict(row) if row else None


def add_attestation(
    claim_id: str,
    token: Optional[str],
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    created_at = _utc_now()
    payload_json = json.dumps(payload)
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO attestations (claim_id, token, payload_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (claim_id, token, payload_json, created_at),
        )
        if token is not None:
            conn.execute(
                "UPDATE attest_links SET used_at = ? WHERE token = ?",
                (created_at, token),
            )
        conn.commit()
        att_id = cur.lastrowid
    return {
        "id": att_id,
        "claim_id": claim_id,
        "token": token,
        "payload": payload,
        "created_at": created_at,
    }


def list_attestations(claim_id: str) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM attestations WHERE claim_id = ? ORDER BY id",
            (claim_id,),
        ).fetchall()
    result: List[Dict[str, Any]] = []
    for row in rows:
        result.append({
            "id": row["id"],
            "claim_id": row["claim_id"],
            "token": row["token"],
            "payload": json.loads(row["payload_json"]),
            "created_at": row["created_at"],
        })
    return result
