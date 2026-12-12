
import json
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse

from main import run
from qa import summary, answer


DB = "agent.db"

with open("config.json") as f:
    CFG = json.load(f)


@asynccontextmanager
async def lifespan(app):
    run(db=DB).close()
    yield


app = FastAPI(
    title="Drone Security Analyst Agent",
    lifespan=lifespan
)


def q(sql, args=()):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(sql, args)]
    con.close()
    return rows


@app.get("/")
def home():
    return FileResponse("index.html")


@app.get("/api/stats")
def stats():
    return {
        "frames": q("SELECT COUNT(*) n FROM frames")[0]["n"],
        "events": q("SELECT COUNT(*) n FROM events")[0]["n"],
        "alerts": q("SELECT COUNT(*) n FROM alerts")[0]["n"],
        "objects": [
            r["label"]
            for r in q("SELECT DISTINCT label FROM events ORDER BY label")
        ],
    }


@app.get("/api/alerts")
def alerts():
    rows = q(
        "SELECT ts, severity, rule, message FROM alerts ORDER BY ts"
    )

    for r in rows:
        r["recommendation"] = CFG["recommendations"].get(r["rule"], "")

    return rows


@app.get("/api/events")
def events(
    obj: str | None = None,
    start: str | None = None,
    end: str | None = None
):
    sql = "SELECT ts, zone, obj_type, label, message FROM events WHERE 1=1"
    args = []

    if obj:
        sql += " AND (obj_type LIKE ? OR label LIKE ?)"
        args += [f"%{obj}%"] * 2

    if start:
        sql += " AND ts >= ?"
        args.append(start)

    if end:
        sql += " AND ts <= ?"
        args.append(end)

    return q(sql + " ORDER BY ts", args)


@app.get("/api/frames")
def frames(start: str | None = None, end: str | None = None):
    sql = """
        SELECT ts, zone, description, altitude, battery
        FROM frames WHERE 1=1
    """
    args = []

    if start:
        sql += " AND ts >= ?"
        args.append(start)

    if end:
        sql += " AND ts <= ?"
        args.append(end)

    return q(sql + " ORDER BY ts", args)


@app.get("/api/summary")
def get_summary():
    con = sqlite3.connect(DB)
    try:
        s = summary(con)
        return {"summary": s}
    finally:
        con.close()


@app.get("/api/ask")
def ask(q: str):
    con = sqlite3.connect(DB)
    try:
        a = answer(con, q)
        return {"answer": a}
    finally:
        con.close()
