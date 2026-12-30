import sqlite3

DB = "sakshi.db"  # ignored by git


def connect():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS statements (pid TEXT, name TEXT, role TEXT, text TEXT)")
    return con


def add_statement(pid, name, role, text):
    con = connect()
    with con:
        con.execute("INSERT INTO statements VALUES (?, ?, ?, ?)", (pid, name, role, text))
    con.close()


def get_statements(pid):
    con = connect()
    rows = con.execute("SELECT name, role, text FROM statements WHERE pid = ?", (pid,)).fetchall()
    con.close()
    return [{"name": n, "role": r, "text": t} for n, r, t in rows]