import json
import sqlite3
from datetime import datetime, timezone

from backend.trust.signing import is_intact, sign

DB = "sakshi.db"  # ignored by git


def connect():
    con = sqlite3.connect(DB)
    con.execute(
        "CREATE TABLE IF NOT EXISTS signed_statements "
        "(pid TEXT, name TEXT, role TEXT, text TEXT, signature TEXT)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS claims ("
        "id TEXT PRIMARY KEY, "
        "parcel_id TEXT NOT NULL, "
        "farmer_label TEXT NOT NULL, "
        "created_at TEXT NOT NULL, "
        "packet_started_at TEXT, "
        "packet_done_at TEXT)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS attest_links ("
        "token TEXT PRIMARY KEY, "
        "claim_id TEXT NOT NULL, "
        "role TEXT NOT NULL)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS attestations ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "claim_id TEXT NOT NULL, "
        "payload_json TEXT NOT NULL, "
        "created_at TEXT NOT NULL)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS packets ("
        "claim_id TEXT NOT NULL, "
        "version INTEGER NOT NULL, "
        "root_hex TEXT NOT NULL, "
        "signature_hex TEXT NOT NULL, "
        "items_json TEXT NOT NULL, "
        "created_at TEXT NOT NULL, "
        "supersedes INTEGER, "
        "PRIMARY KEY (claim_id, version))"
    )
    return con


def _claim_dict(row):
    """Turn a claims table row into an API dict with derived status."""
    claim_id, parcel_id, farmer_label, created_at, started_at, done_at = row
    return {
        "id": claim_id,
        "parcel_id": parcel_id,
        "farmer_label": farmer_label,
        "status": "packet_done" if done_at else "draft",
        "created_at": created_at,
        "packet_started_at": started_at,
        "packet_done_at": done_at,
    }


def _next_claim_id(con):
    """Generate the next sequential CLM-XXXX id without reusing deleted ids."""
    rows = con.execute("SELECT id FROM claims").fetchall()
    numbers = []
    for (claim_id,) in rows:
        if claim_id.startswith("CLM-") and claim_id[4:].isdigit():
            numbers.append(int(claim_id[4:]))
    next_num = max(numbers, default=0) + 1
    return f"CLM-{next_num:04d}"


def create_claim(parcel_id, farmer_label):
    con = connect()
    created_at = datetime.now(timezone.utc).isoformat()
    with con:
        claim_id = _next_claim_id(con)
        con.execute(
            "INSERT INTO claims (id, parcel_id, farmer_label, created_at) "
            "VALUES (?, ?, ?, ?)",
            (claim_id, parcel_id, farmer_label, created_at),
        )
        row = con.execute(
            "SELECT id, parcel_id, farmer_label, created_at, "
            "packet_started_at, packet_done_at FROM claims WHERE id = ?",
            (claim_id,),
        ).fetchone()
    con.close()
    return _claim_dict(row)


def list_claims():
    con = connect()
    rows = con.execute(
        "SELECT id, parcel_id, farmer_label, created_at, "
        "packet_started_at, packet_done_at FROM claims ORDER BY id"
    ).fetchall()
    con.close()
    return [_claim_dict(r) for r in rows]


def get_claim(claim_id):
    con = connect()
    row = con.execute(
        "SELECT id, parcel_id, farmer_label, created_at, "
        "packet_started_at, packet_done_at FROM claims WHERE id = ?",
        (claim_id,),
    ).fetchone()
    con.close()
    return _claim_dict(row) if row else None


def get_attestations(claim_id):
    con = connect()
    rows = con.execute(
        "SELECT id, claim_id, payload_json, created_at "
        "FROM attestations WHERE claim_id = ? ORDER BY id",
        (claim_id,),
    ).fetchall()
    con.close()
    return [
        {
            "id": row_id,
            "claim_id": c_id,
            "payload": json.loads(payload_json),
            "created_at": created_at,
        }
        for row_id, c_id, payload_json, created_at in rows
    ]


def get_packets(claim_id):
    con = connect()
    rows = con.execute(
        "SELECT version, root_hex, signature_hex, created_at, supersedes "
        "FROM packets WHERE claim_id = ? ORDER BY version",
        (claim_id,),
    ).fetchall()
    con.close()
    return [
        {
            "version": version,
            "root_hex": root_hex,
            "signature_hex": signature_hex,
            "created_at": created_at,
            "supersedes": supersedes,
        }
        for version, root_hex, signature_hex, created_at, supersedes in rows
    ]


def add_statement(pid, name, role, text):
    con = connect()
    with con:
        con.execute(
            "INSERT INTO signed_statements VALUES (?, ?, ?, ?, ?)",
            (pid, name, role, text, sign([pid, name, role, text])),
        )
    con.close()


def get_statements(pid):
    con = connect()
    rows = con.execute(
        "SELECT name, role, text, signature FROM signed_statements WHERE pid = ?",
        (pid,),
    ).fetchall()
    con.close()
    return [
        {"name": n, "role": r, "text": t, "intact": is_intact([pid, n, r, t], s)}
        for n, r, t, s in rows
    ]
