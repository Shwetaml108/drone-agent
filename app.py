
import json
import os
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse

from main import run
from qa import summary, answer


CFG = json.load(open("config.json", encoding="utf-8"))

SOURCES = {
    "sim": ("scenario.json", "agent.db"),
    "real": ("real_video.json", "real_video.db")
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Build both databases when the application starts.
    for scenario, db in SOURCES.values():
        if os.path.exists(scenario):
            con = run(scenario=scenario, db=db)
            con.close()

    yield


app = FastAPI(
    title="Drone Security Analyst Agent",
    lifespan=lifespan
)


def db_for(source):
    return SOURCES.get(source, SOURCES["sim"])[1]


def q(source, sql, args=()):
    con = sqlite3.connect(db_for(source))
    con.row_factory = sqlite3.Row

    rows = [
        dict(row)
        for row in con.execute(sql, args)
    ]

    con.close()
    return rows


@app.get("/")
def home():
    return FileResponse("index.html")


@app.get("/api/stats")
def stats(source: str = "sim"):
    return {
        "frames": q(
            source,
            "SELECT COUNT(*) n FROM frames"
        )[0]["n"],

        "events": q(
            source,
            "SELECT COUNT(*) n FROM events"
        )[0]["n"],

        "alerts": q(
            source,
            "SELECT COUNT(*) n FROM alerts"
        )[0]["n"],

        "objects": [
            row["label"]
            for row in q(
                source,
                "SELECT DISTINCT label FROM events ORDER BY label"
            )
        ]
    }


@app.get("/api/alerts")
def alerts(source: str = "sim"):
    rows = q(
        source,
        "SELECT ts, severity, rule, message FROM alerts ORDER BY ts"
    )

    for row in rows:
        row["recommendation"] = CFG["recommendations"].get(
            row["rule"], ""
        )

    return rows


@app.get("/api/events")
def events(
    obj: str | None = None,
    start: str | None = None,
    end: str | None = None,
    source: str = "sim"
):
    sql = """
        SELECT ts, zone, obj_type, label, message
        FROM events
        WHERE 1=1
    """

    args = []

    if obj:
        sql += " AND (obj_type LIKE ? OR label LIKE ?)"
        args += [f"%{obj}%", f"%{obj}%"]

    if start:
        sql += " AND ts >= ?"
        args.append(start)

    if end:
        sql += " AND ts <= ?"
        args.append(end)

    sql += " ORDER BY ts"

    return q(source, sql, args)


@app.get("/api/frames")
def frames(
    start: str | None = None,
    end: str | None = None,
    source: str = "sim"
):
    sql = """
        SELECT ts, zone, description, altitude, battery
        FROM frames
        WHERE 1=1
    """

    args = []

    if start:
        sql += " AND ts >= ?"
        args.append(start)

    if end:
        sql += " AND ts <= ?"
        args.append(end)

    sql += " ORDER BY ts"

    return q(source, sql, args)


@app.get("/api/summary")
def get_summary(source: str = "sim"):
    con = sqlite3.connect(db_for(source))

    result = summary(con)

    con.close()

    return {"summary": result}


@app.get("/api/ask")
def ask(q: str, source: str = "sim"):
    con = sqlite3.connect(db_for(source))

    result = answer(con, q)

    con.close()

    return {"answer": result}
