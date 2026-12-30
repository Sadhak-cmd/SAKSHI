import sqlite3

from backend.trust.signing import is_intact, sign

DB = "sakshi.db"  # ignored by git


def connect():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS signed_statements (pid TEXT, name TEXT, role TEXT, text TEXT, signature TEXT)")
    return con


def add_statement(pid, name, role, text):
    con = connect()
    with con:
        con.execute("INSERT INTO signed_statements VALUES (?, ?, ?, ?, ?)",
                    (pid, name, role, text, sign([pid, name, role, text])))
    con.close()


def get_statements(pid):
    con = connect()
    rows = con.execute("SELECT name, role, text, signature FROM signed_statements WHERE pid = ?", (pid,)).fetchall()
    con.close()
    return [{"name": n, "role": r, "text": t, "intact": is_intact([pid, n, r, t], s)} for n, r, t, s in rows]